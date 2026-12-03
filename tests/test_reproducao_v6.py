"""Critério de aceite do entregável: o backtest da CLI, feito a partir dos artefatos
com `config/v6.yaml`, reproduz os resultados da v6 (todas as configurações, com e sem
regime, BL sem views, média-variância, pesos iguais e Ibovespa). A oficial agora é a v7
(tests/test_reproducao_v7.py), com os mesmos modelos; a v6 continua reproduzível.

Tolerância: 1e-9 em todo número (na máquina de referência, macOS arm64, sai bit a
bit ou no último dígito); 1e-6 em `retorno_mensal`, que o JSON grava arredondado em
6 casas (um valor colado na fronteira do arredondamento pode virar a 6ª casa).
Lento (~1 min): `uv run pytest -m reproducao`."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
OFICIAIS = {
    "calibradas": RAIZ / "alocacao/resultados/versoes/v6_rede_calibrada/comparacao_run_backtest.json",
    "sem_views": RAIZ / "alocacao/resultados/versoes/v6_sem_views_referencia/comparacao_run_backtest.json",
}
TOL, TOL_ARREDONDADO = 1e-9, 1e-6

pytestmark = pytest.mark.reproducao


def diferencas(obtido, esperado, caminho="") -> list[str]:
    """Lista legível de tudo que difere (chaves, tipos ou números fora da tolerância)."""
    if isinstance(esperado, dict):
        if not isinstance(obtido, dict):
            return [f"{caminho}: esperado dict, veio {type(obtido).__name__}"]
        erros = [f"{caminho}: chaves diferentes {sorted(set(obtido) ^ set(esperado))}"] if set(obtido) != set(esperado) else []
        for chave in set(obtido) & set(esperado):
            erros += diferencas(obtido[chave], esperado[chave], f"{caminho}/{chave}")
        return erros
    if isinstance(esperado, float) or isinstance(obtido, float):
        if obtido is None or esperado is None:
            return [] if obtido is esperado else [f"{caminho}: {obtido} != {esperado}"]
        tol = TOL_ARREDONDADO if "/retorno_mensal/" in caminho else TOL
        if math.isnan(esperado) and math.isnan(obtido):
            return []
        return [] if abs(obtido - esperado) <= tol else [f"{caminho}: {obtido!r} != {esperado!r} (dif {abs(obtido - esperado):.2e})"]
    return [] if obtido == esperado else [f"{caminho}: {obtido!r} != {esperado!r}"]


@pytest.fixture(scope="module")
def bruto():
    from adda import backtest, configuracao

    return backtest.rodar(configuracao.carregar(configuracao.CONFIG_V6))


@pytest.fixture(scope="module")
def resultado(bruto):
    # mesmo caminho de gravação do JSON oficial (json.dump com default=str)
    return {doc: json.loads(json.dumps(bruto[doc], default=str)) for doc in OFICIAIS}


@pytest.mark.parametrize("doc", list(OFICIAIS))
def test_backtest_reproduz_o_json_oficial(resultado, doc):
    esperado = json.loads(OFICIAIS[doc].read_text(encoding="utf-8"))
    erros = diferencas(resultado[doc], esperado)
    assert not erros, f"{len(erros)} diferença(s):\n" + "\n".join(sorted(erros)[:30])


def test_sjm_persistido_reproduz_o_regime_oficial():
    from adda import artefatos, configuracao
    from mega_brain import painel

    cfg = configuracao.carregar(configuracao.CONFIG_V6)
    configuracao.aplicar(cfg)
    panel = painel.construir_painel()
    regime = artefatos.regime_por_mes(artefatos.carregar(cfg), panel)
    oficial = json.loads((RAIZ / "regime/resultados_v2/regime_final.json").read_text(encoding="utf-8"))["regime_avaliacao_online"]
    esperado = pd.Series({pd.Timestamp(k): v for k, v in oficial.items()})
    pd.testing.assert_series_equal(regime.reindex(esperado.index).astype(int), esperado.astype(int), check_names=False)


@pytest.mark.parametrize("mes", ["2022-01", "2023-06", "2025-12", "2026-01", "2026-05"])
def test_allocate_igual_a_linha_do_backtest(bruto, mes):
    from adda import alocar, configuracao

    cfg = configuracao.carregar(configuracao.CONFIG_V6)
    a = alocar.calcular(cfg, mes)
    linha = bruto["_pesos"]["bl"]["combined_com_regime"].loc[pd.Timestamp(f"{mes}-01")]
    obtido = a.atual.pesos.reindex(linha.index, fill_value=0.0)
    pd.testing.assert_series_equal(obtido, linha, check_exact=False, rtol=0, atol=1e-12, check_names=False)


@pytest.mark.parametrize("config, mes", [("dspy", "2024-07"), ("baseline", "2022-12")])
def test_allocate_igual_ao_backtest_nas_outras_configuracoes(bruto, config, mes):
    """dspy é GRU (float32 depende do lote): o allocate tem de prever o bloco anual inteiro."""
    from adda import alocar, configuracao

    cfg = configuracao.carregar(configuracao.CONFIG_V6)
    a = alocar.calcular(cfg, mes, configuracao=config)
    linha = bruto["_pesos"]["bl"][f"{config}_com_regime"].loc[pd.Timestamp(f"{mes}-01")]
    pd.testing.assert_series_equal(a.atual.pesos.reindex(linha.index, fill_value=0.0), linha,
                                   check_exact=False, rtol=0, atol=1e-12, check_names=False)


@pytest.mark.parametrize("tipo", ["min_risk", "max_ret", "max_sharpe"])
def test_markowitz_recebe_covariancia_positiva_semidefinida(monkeypatch, tipo):
    """A Riskfolio tira a raiz da matriz: com autovalor negativo (covariância par a par
    crua) ela otimizaria outro risco. Tem de receber a Σ do Black-Litterman, todo mês."""
    import numpy as np

    from adda import configuracao
    from alocacao import backtest_alternativos, covariancia
    from mega_brain import painel

    cfg = configuracao.carregar(configuracao.CONFIG_V6)
    configuracao.aplicar(cfg)
    panel = painel.construir_painel()
    retornos = covariancia.retorno_realizado(panel, cfg.alocacao.volume_minimo)
    entregues = []
    monkeypatch.setattr(backtest_alternativos, tipo, lambda retorno, referencia, sigma, teto: entregues.append(sigma))
    datas = pd.date_range(*cfg.treino["janela_avaliacao"], freq="MS")
    for data in datas:
        backtest_alternativos.pesos_do_mes_mv(retornos, panel["cdi"].groupby(level="data").first() / 100, data, tipo,
                                              panel, cfg.alocacao)
    assert len(entregues) == len(datas) == 53
    for data, sigma in zip(datas, entregues):
        assert np.linalg.eigvalsh(sigma.values).min() > 0, f"{tipo} {data:%Y-%m}: Σ com autovalor <= 0"
        pd.testing.assert_frame_equal(sigma, covariancia.matriz_covariancia(retornos, panel, data,
                                                                            cfg.alocacao.historico_minimo_meses))
