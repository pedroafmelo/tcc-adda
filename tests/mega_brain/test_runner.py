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


def _alvo(panel: pd.DataFrame) -> pd.Series:
    """Alvo com Ibovespa sintético zerado (todos os ativos são membros)."""
    datas = panel.index.get_level_values("data").unique()
    return runner.calcular_alvo(panel, pd.Series(0.0, index=datas))


def _painel_com_n_meses(n: int) -> pd.DataFrame:
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=n, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    return pd.DataFrame(
        {"preco": rng.uniform(10, 100, len(index)), "peso_ibov": 1.0},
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


def test_rodar_lote_salva_candidata_valida_no_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)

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
    retorno_futuro = _alvo(panel)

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
    retorno_futuro = _alvo(panel)

    salvas = runner.rodar_lote_baseline(panel, retorno_futuro)

    assert len(salvas) == 5
    assert all(registro["rota"] == "baseline" for registro in salvas)
    linhas = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 5


def test_rodar_lote_nao_salva_candidata_que_falha_validacao(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "CANDIDATES_DIR", tmp_path)
    monkeypatch.setattr(runner, "MANIFEST", tmp_path / "manifest.jsonl")

    panel = _painel_com_n_meses(12)
    retorno_futuro = _alvo(panel)

    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa(CODE_INVALIDO_LOOKAHEAD, "Look-ahead proposital.")

    salvas = runner.rodar_lote(1, client, panel, retorno_futuro)

    assert salvas == []
    assert not (tmp_path / "manifest.jsonl").exists()


def test_calcular_alvo_e_excesso_sobre_ibov_so_para_membros():
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    indice = pd.MultiIndex.from_product([["A", "B"], datas], names=["ativo", "data"])
    panel = pd.DataFrame(
        {
            "preco": [100.0, 110.0, 121.0, 50.0, 40.0, 60.0],
            # B só é membro no 2º mês
            "peso_ibov": [1.0, 1.0, 1.0, float("nan"), 2.0, float("nan")],
        },
        index=indice,
    )
    retorno_ibov = pd.Series([0.05, 0.02, float("nan")], index=datas)

    alvo = runner.calcular_alvo(panel, retorno_ibov)

    assert alvo.loc[("A", datas[0])] == pytest.approx(0.10 - 0.05)
    assert alvo.loc[("B", datas[1])] == pytest.approx(0.50 - 0.02)
    assert pd.isna(alvo.loc[("B", datas[0])])  # não-membro: sem alvo
    assert pd.isna(alvo.loc[("A", datas[2])])  # sem preço seguinte


FEATURES_DISTINTAS = [
    "def compute_feature(panel):\n    return panel['preco']\n",
    "def compute_feature(panel):\n    return panel['preco'].groupby(level='ativo').pct_change()\n",
    "def compute_feature(panel):\n"
    "    return panel['preco'].groupby(level='ativo').transform(lambda s: s.rolling(3).std())\n",
]
CODE_QUEBRADO = "def compute_feature(panel):\n    return 1 / 0\n"


def _gerador(codigos, chamadas):
    fila = iter(codigos)

    def gerar_fn(justificativas_aceitas):
        chamadas.append(list(justificativas_aceitas))
        codigo = next(fila)
        return codigo, f"ideia {len(chamadas)}"

    return gerar_fn


def test_lote_para_ao_atingir_n_aceitas(tmp_path):
    manifest = tmp_path / "m.jsonl"
    panel = _painel_com_n_meses(12)
    chamadas = []
    gerar = _gerador([CODE_QUEBRADO] + FEATURES_DISTINTAS, chamadas)

    salvas = runner._rodar_lote_generico(
        2, gerar, "structured", panel, _alvo(panel), rodada=1, manifest=manifest, max_tentativas=10
    )

    assert len(salvas) == 2
    assert len(chamadas) == 3  # 1 quebrada + 2 aceitas, para aí
    assert all(r["rodada"] == 1 for r in salvas)


def test_lote_respeita_max_tentativas(tmp_path):
    panel = _painel_com_n_meses(12)
    chamadas = []
    gerar = _gerador([CODE_QUEBRADO] * 10, chamadas)

    salvas = runner._rodar_lote_generico(
        5, gerar, "structured", panel, _alvo(panel), rodada=1, manifest=tmp_path / "m.jsonl", max_tentativas=4
    )

    assert salvas == []
    assert len(chamadas) == 4


def test_lote_retoma_rodada_interrompida(tmp_path):
    manifest = tmp_path / "m.jsonl"
    panel = _painel_com_n_meses(12)
    alvo = _alvo(panel)
    runner._rodar_lote_generico(1, _gerador(FEATURES_DISTINTAS[:1], []), "structured", panel, alvo, 1, manifest, 5)

    chamadas = []
    novas = runner._rodar_lote_generico(
        2, _gerador(FEATURES_DISTINTAS[1:], chamadas), "structured", panel, alvo, 1, manifest, 5
    )

    assert len(chamadas) == 1  # só falta 1 pra chegar em 2
    assert chamadas[0] == ["ideia 1"]  # a aceita antes entra no contexto
    linhas = [json.loads(l) for l in manifest.read_text().splitlines()]
    assert [l["id"] for l in linhas] == [0, 1]
    assert len(novas) == 1
