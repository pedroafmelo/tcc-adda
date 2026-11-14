"""Testes do runner (mega_brain/runner.py). Sem chamada real de API (client
mockado) e sem escrever em mega_brain/candidates/ de verdade (monkeypatch do
caminho do manifest para um tmp_path)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

from mega_brain import contract, runner, scoring


def _painel_com_n_meses(n: int) -> pd.DataFrame:
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=n, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame(
        {"preco": rng.uniform(10, 100, len(index))},
        index=index,
    )


def _resposta_falsa(code: str, justificativa: str) -> SimpleNamespace:
    return SimpleNamespace(
        content=[
            SimpleNamespace(
                type="text",
                text=json.dumps({"code": code, "justificativa": justificativa}),
            )
        ]
    )


CODE_VALIDO = """
def compute_feature(panel):
    preco = panel['preco']
    media_movel = preco.groupby(level='ativo').transform(
        lambda s: s.rolling(3).mean()
    )
    return preco / media_movel - 1
"""

CODE_INVALIDO_LOOKAHEAD = """
def compute_feature(panel):
    return panel['preco'].shift(-1)
"""


def test_calcular_retorno_futuro_bate_com_calculo_manual():
    ativos = ["A", "B"]
    datas = pd.date_range("2020-01-31", periods=3, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame({"preco": [100.0, 110.0, 121.0, 100.0, 90.0, 81.0]}, index=index)

    resultado = runner.calcular_retorno_futuro(panel)

    # A sobe 10% ao mês, B cai 10% ao mês -- média do universo é ~0% cada mês,
    # então o retorno excedente de cada ativo deve bater com o retorno bruto
    primeira_data = datas[0]
    assert resultado.loc[("A", primeira_data)] == pytest.approx(0.10, abs=1e-9)
    assert resultado.loc[("B", primeira_data)] == pytest.approx(-0.10, abs=1e-9)


def test_calcular_retorno_futuro_real_usa_benchmark_do_ibov_nao_a_media():
    ativos = ["A", "B"]
    datas = pd.date_range("2020-01-31", periods=3, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    panel = pd.DataFrame({"preco": [100.0, 110.0, 121.0, 100.0, 90.0, 81.0]}, index=index)
    # A sobe 10% ao mes, B cai 10% ao mes -- media do universo seria ~0%,
    # mas o Ibov "real" sobe 5% no primeiro mes: o excedente tem que refletir
    # esse benchmark, nao a media entre A e B
    retorno_ibov_futuro = pd.Series([0.05, np.nan, np.nan], index=datas)

    resultado = runner.calcular_retorno_futuro_real(panel, retorno_ibov_futuro)

    primeira_data = datas[0]
    assert resultado.loc[("A", primeira_data)] == pytest.approx(0.10 - 0.05, abs=1e-9)
    assert resultado.loc[("B", primeira_data)] == pytest.approx(-0.10 - 0.05, abs=1e-9)


def test_calcular_retorno_futuro_real_ic_e_sharpe_batem_com_a_proxy():
    # prova empirica da equivalencia matematica discutida no checkpoint:
    # trocar o benchmark (mesma constante por mes) nao muda IC nem Sharpe
    ativos = [f"A{i}" for i in range(8)]
    datas = pd.date_range("2020-01-31", periods=6, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    preco_inicial = rng.uniform(10, 100, len(ativos))
    precos = [preco_inicial]
    for _ in range(5):
        precos.append(precos[-1] * (1 + rng.standard_normal(len(ativos)) * 0.05))
    panel = pd.DataFrame({"preco": np.concatenate(precos)}, index=index)

    retorno_proxy = runner.calcular_retorno_futuro(panel)
    retorno_ibov_futuro = pd.Series(rng.standard_normal(len(datas)) * 0.03, index=datas)
    retorno_real = runner.calcular_retorno_futuro_real(panel, retorno_ibov_futuro)

    # a equivalencia de Sharpe só vale pra pesos que somam zero por mês (por
    # isso avaliacao.avaliar_previsoes SEMPRE normaliza antes de pontuar) --
    # uma feature crua, sem normalizar, não tem essa garantia
    feature_crua = pd.Series(rng.standard_normal(len(index)), index=index)
    feature = contract.normalizar_cross_sectional(feature_crua)
    ic_proxy = scoring.calcular_ic_spearman(feature, retorno_proxy, minimo_ativos=5)
    ic_real = scoring.calcular_ic_spearman(feature, retorno_real, minimo_ativos=5)
    sharpe_proxy = scoring.calcular_sharpe_carteira(feature, retorno_proxy)
    sharpe_real = scoring.calcular_sharpe_carteira(feature, retorno_real)

    assert ic_proxy == pytest.approx(ic_real)
    assert sharpe_proxy == pytest.approx(sharpe_real)


def test_rodar_lote_salva_candidata_valida_no_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = runner.calcular_retorno_futuro(panel)

    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa(CODE_VALIDO, "Momentum de preço.")

    salvas = runner.rodar_lote(1, client, panel, retorno_futuro)

    assert len(salvas) == 1
    assert salvas[0]["rota"] == "structured"
    linhas = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 1
    registro = json.loads(linhas[0])
    assert registro["justificativa"] == "Momentum de preço."


def test_rodar_lote_nao_reinicia_id_em_chamadas_seguintes(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = runner.calcular_retorno_futuro(panel)

    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa(CODE_VALIDO, "Momentum de preço.")

    runner.rodar_lote(1, client, panel, retorno_futuro)
    runner.rodar_lote(1, client, panel, retorno_futuro)

    linhas = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ids = [json.loads(linha)["id"] for linha in linhas]
    assert ids == [0, 1]


def test_codigo_como_compute_feature_renomeia_a_funcao():
    from mega_brain import baseline

    codigo = runner._codigo_como_compute_feature(baseline.qualidade_roe)

    assert codigo.startswith("def compute_feature(")
    assert "qualidade_roe" not in codigo.split("\n", 1)[0]


def test_rodar_lote_baseline_salva_as_5_features_no_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(36)
    rng = np.random.RandomState(1)
    n = len(panel)
    panel = panel.assign(
        p_l=rng.uniform(-20, 40, n),
        valor_mercado=rng.uniform(1e6, 1e9, n),
        roe=rng.uniform(-50, 50, n),
        trends_ticker=rng.uniform(0, 100, n),
    )
    retorno_futuro = runner.calcular_retorno_futuro(panel)

    salvas = runner.rodar_lote_baseline(panel, retorno_futuro)

    assert len(salvas) == 5
    assert all(registro["rota"] == "baseline" for registro in salvas)
    linhas = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 5


def test_rodar_lote_nao_salva_candidata_que_falha_validacao(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = runner.calcular_retorno_futuro(panel)

    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa(CODE_INVALIDO_LOOKAHEAD, "Look-ahead proposital.")

    salvas = runner.rodar_lote(1, client, panel, retorno_futuro)

    assert salvas == []
    assert not (tmp_path / "manifest.jsonl").exists()
