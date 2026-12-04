"""`backtest.detalhar_mes` (função única do BL parametrizada): com os parâmetros
padrão tem de dar exatamente o cálculo antigo, e expor o que o allocate/PDF usam."""

from __future__ import annotations

import importlib

import numpy as np
import pandas as pd
import pytest

from alocacao import backtest, black_litterman, covariancia, executar_comparacao, markowitz, views
from alocacao.parametros import ParametrosAlocacao

DATA = pd.Timestamp("2015-01-01")


def _painel(n_ativos=14, n_meses=72, volume_baixo=None, sem_historico=None, seed=0):
    rng = np.random.default_rng(seed)
    ativos = [f"A{i:02d}" for i in range(n_ativos)]
    datas = pd.date_range("2010-01-01", periods=n_meses, freq="MS")
    indice = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    retornos = rng.normal(0.01, 0.06, size=len(indice))
    panel = pd.DataFrame(index=indice)
    panel["preco"] = 100 * pd.Series(1 + retornos, index=indice).groupby(level="ativo").cumprod()
    panel["volume_financeiro"] = 1_000_000.0
    if volume_baixo:
        panel.loc[volume_baixo, "volume_financeiro"] = 1_000.0  # abaixo do filtro de liquidez
    if sem_historico:
        panel.loc[(sem_historico, slice(None, "2013-06-01")), "preco"] = np.nan  # IPO recente
    panel["peso_ibov"] = 1.0 / n_ativos
    panel["cdi"] = 0.8
    return panel


def _ibov(datas, media=0.012):
    rng = np.random.default_rng(1)
    return pd.Series(rng.normal(media, 0.05, len(datas)), index=datas)


def _previsoes(panel, seed=2):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(size=len(panel)), index=panel.index)


def _calculo_antigo(previsoes, panel, retorno, ibov, regime, ic, teto=0.10):
    """Cópia literal da sequência de pesos_do_mes antes da parametrização."""
    membros = covariancia.membros_investiveis(panel, retorno, DATA)
    sigma = covariancia.matriz_covariancia(retorno, panel, DATA)
    pesos_mkt = covariancia.pesos_mercado(panel, DATA, retorno)
    delta = covariancia.delta_mercado(ibov, panel, DATA)
    pi = covariancia.prior_equilibrio(sigma, pesos_mkt, delta)
    q = views.views_calibradas(previsoes, DATA, membros, sigma, pi, ic)
    omega = views.omega_das_views(sigma, q)
    fator = 2.0 if regime == 1 else 1
    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega * fator, tau=views.TAU)
    return markowitz.otimizar_pesos(posterior, sigma, delta * fator, teto)


@pytest.mark.parametrize("regime", [None, 0, 1])
def test_default_igual_ao_calculo_antigo(regime):
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)

    resultado = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, regime, 0.05)

    pd.testing.assert_series_equal(resultado.pesos, _calculo_antigo(previsoes, panel, retorno, ibov, regime, 0.05))


def test_pesos_do_mes_continua_igual(monkeypatch):
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)
    monkeypatch.setattr(backtest.consulta, "regime_em", lambda data, resultados_dir=None: 1)

    pesos = backtest.pesos_do_mes(previsoes, panel, retorno, ibov, DATA, True, 0.10, ic=0.05)

    pd.testing.assert_series_equal(pesos, _calculo_antigo(previsoes, panel, retorno, ibov, 1, 0.05))


def test_campos_do_resultado():
    panel = _painel(volume_baixo=(["A00"], slice(None)), sem_historico="A01")
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())

    resultado = backtest.detalhar_mes(_previsoes(panel), panel, retorno, ibov, DATA, 1, 0.05)

    assert resultado.pesos.sum() == pytest.approx(1.0, abs=1e-6)
    assert resultado.pesos.max() <= 0.10 + 1e-6
    assert resultado.excluidos_liquidez == ["A00"]
    assert resultado.excluidos_historico == ["A01"]
    assert resultado.fator == 2.0 and resultado.regime == 1
    assert set(resultado.views.index) == set(resultado.pesos.index)
    assert resultado.pesos_mercado.sum() == pytest.approx(1.0)


def test_contingencia_quando_delta_implicito_negativo():
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique(), media=-0.03)  # Ibov perdendo do CDI

    resultado = backtest.detalhar_mes(None, panel, retorno, ibov, DATA, None, 0.0,
                                      ParametrosAlocacao(delta_contingencia=3.0))

    assert resultado.contingencia and resultado.delta == 3.0 and resultado.delta_implicito < 0
    assert resultado.views.empty  # IC 0 -> sem views


def test_teto_inviavel_da_erro_claro():
    panel = _painel(n_ativos=14)
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    with pytest.raises(ValueError, match="teto"):
        backtest.detalhar_mes(None, panel, retorno, ibov, DATA, None, 0.0, ParametrosAlocacao(teto_por_ativo=0.05))


def test_parametros_mudam_o_resultado():
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)
    base = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05).pesos
    for params in (ParametrosAlocacao(g_regime=5.0), ParametrosAlocacao(teto_por_ativo=0.2)):
        outro = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05, params).pesos
        assert not np.allclose(outro.reindex(base.index).values, base.values)


def test_regime_desligado_no_omega_e_no_delta_e_igual_a_sem_regime():
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)

    def pesos(regime, **troca):
        p = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, regime, 0.05, ParametrosAlocacao(**troca)).pesos
        return p.sort_index().values

    sem_regime, com_regime = pesos(None), pesos(1)
    assert np.allclose(pesos(1, regime_no_omega=False, regime_no_delta=False), sem_regime, atol=1e-6)
    for parcial in (pesos(1, regime_no_delta=False), pesos(1, regime_no_omega=False)):
        # cada metade muda a carteira e nenhuma sozinha é o efeito inteiro
        assert not np.allclose(parcial, sem_regime, atol=1e-6)
        assert not np.allclose(parcial, com_regime, atol=1e-6)


def test_tau_nao_muda_os_pesos_porque_omega_e_proporcional_a_tau():
    """Ω = τ·diag(Σ) e o prior usa (τΣ)⁻¹: τ escala as duas precisões juntas e
    cancela no posterior -- a sensibilidade a τ é nula por construção."""
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)
    base = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05).pesos
    outro = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05, ParametrosAlocacao(tau=0.5)).pesos
    assert np.allclose(outro.values, base.values, atol=1e-6)


def test_custo_parametrizado_muda_o_liquido():
    datas = pd.date_range("2022-01-01", periods=3, freq="MS")
    pesos = pd.DataFrame({"A": [1.0, 0.0, 1.0], "B": [0.0, 1.0, 0.0]}, index=datas)
    indice = pd.MultiIndex.from_product([["A", "B"], datas], names=["ativo", "data"])
    retorno_futuro = pd.Series(0.01, index=indice)
    cdi = pd.Series(0.005, index=datas)
    sem_custo = executar_comparacao._metricas(pesos, retorno_futuro, cdi, custo_bps=0.0)
    padrao = executar_comparacao._metricas(pesos, retorno_futuro, cdi)
    caro = executar_comparacao._metricas(pesos, retorno_futuro, cdi, custo_bps=0.01)
    assert sem_custo["acumulado_liquido"] == pytest.approx(sem_custo["acumulado_bruto"])
    assert caro["acumulado_liquido"] < padrao["acumulado_liquido"] < sem_custo["acumulado_liquido"]


def test_import_de_backtest_alternativos_nao_monta_painel(monkeypatch):
    from alocacao import backtest_alternativos
    from mega_brain import painel

    def explode():
        raise AssertionError("construir_painel no import")

    monkeypatch.setattr(painel, "construir_painel", explode)
    importlib.reload(backtest_alternativos)


def test_volatilidade_residual_encolhe_as_views_e_nao_mexe_no_bl_sem_views():
    panel = _painel()
    retorno = covariancia.retorno_realizado(panel)
    ibov = _ibov(panel.index.get_level_values("data").unique())
    previsoes = _previsoes(panel)
    residual = ParametrosAlocacao(volatilidade_views="residual")

    total = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05)
    outro = backtest.detalhar_mes(previsoes, panel, retorno, ibov, DATA, 1, 0.05, residual)

    afastamento = lambda r: (r.views - r.pi.loc[r.views.index]).abs()
    assert (afastamento(outro) <= afastamento(total) + 1e-12).all()  # ω <= σ: views menores ou iguais
    assert not np.allclose(afastamento(outro), afastamento(total))
    sem_views = backtest.detalhar_mes(None, panel, retorno, ibov, DATA, 1, 0.0, residual)
    pd.testing.assert_series_equal(sem_views.pesos, backtest.detalhar_mes(None, panel, retorno, ibov, DATA, 1, 0.0).pesos)
