"""Testes do scoring de candidatas (mega_brain/scoring.py): IC de Spearman + Sharpe."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mega_brain import scoring


def _serie_sintetica(n_ativos: int, n_meses: int, seed: int) -> pd.Series:
    rng = np.random.RandomState(seed)
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range("2020-01-31", periods=n_meses, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    return pd.Series(rng.standard_normal(len(index)), index=index)


def test_ic_spearman_com_relacao_perfeita_da_ic_maximo():
    feature = _serie_sintetica(n_ativos=6, n_meses=8, seed=0)
    retorno = feature**3  # transformação monotônica, preserva os ranks dentro de cada mês

    ic = scoring.calcular_ic_spearman(feature, retorno, minimo_ativos=5)

    assert ic == pytest.approx(1.0)


def test_ic_spearman_sem_relacao_da_ic_proximo_de_zero():
    feature = _serie_sintetica(n_ativos=6, n_meses=200, seed=1)
    retorno = _serie_sintetica(n_ativos=6, n_meses=200, seed=2)

    ic = scoring.calcular_ic_spearman(feature, retorno, minimo_ativos=5)

    assert abs(ic) < 0.3


def test_ic_spearman_ignora_mes_com_poucos_ativos_validos():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=2, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])

    feature = pd.Series(np.nan, index=index)
    retorno = pd.Series(np.nan, index=index)
    data_boa, data_ruim = datas[0], datas[1]

    # mês bom: 6 ativos válidos, relação perfeita positiva.
    for i, ativo in enumerate(ativos):
        feature.loc[(ativo, data_boa)] = float(i)
        retorno.loc[(ativo, data_boa)] = float(i)

    # mês ruim: só 2 ativos válidos (< minimo_ativos=5), relação perfeita
    # NEGATIVA — se entrasse na média, puxaria o IC de 1.0 pra 0.0.
    feature.loc[(ativos[0], data_ruim)] = 1.0
    feature.loc[(ativos[1], data_ruim)] = 2.0
    retorno.loc[(ativos[0], data_ruim)] = 2.0
    retorno.loc[(ativos[1], data_ruim)] = 1.0

    ic = scoring.calcular_ic_spearman(feature, retorno, minimo_ativos=5)

    assert ic == pytest.approx(1.0)


def test_sharpe_carteira_bate_com_calculo_manual():
    ativos = ["A", "B"]
    datas = pd.date_range("2020-01-31", periods=3, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])

    feature = pd.Series([1.0, 1.0, 1.0, -1.0, -1.0, -1.0], index=index)
    retorno = pd.Series([0.10, 0.05, 0.15, -0.10, -0.05, -0.15], index=index)

    sharpe = scoring.calcular_sharpe_carteira(feature, retorno)

    retornos_portfolio_esperado = pd.Series([0.10, 0.05, 0.15])
    esperado = (
        retornos_portfolio_esperado.mean()
        / retornos_portfolio_esperado.std()
        * np.sqrt(12)
    )
    assert sharpe == pytest.approx(esperado)


def test_sharpe_carteira_ignora_data_com_feature_toda_zero():
    ativos = ["A", "B"]
    datas = pd.date_range("2020-01-31", periods=2, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])

    feature = pd.Series([1.0, 0.0, -1.0, 0.0], index=index)  # d1: [1,-1], d2: [0,0]
    retorno = pd.Series([0.10, 0.05, -0.10, -0.05], index=index)

    sharpe = scoring.calcular_sharpe_carteira(feature, retorno)

    # só a data 1 sobra válida; desvio-padrão de 1 ponto é indefinido (NaN),
    # então o Sharpe tem que ser NaN, não um erro de divisão por zero.
    assert np.isnan(sharpe)


def test_ic_mensal_devolve_uma_linha_por_mes_com_nan_no_mes_ruim():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2020-01-31", periods=2, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])

    feature = pd.Series(np.nan, index=index)
    retorno = pd.Series(np.nan, index=index)
    data_boa, data_ruim = datas[0], datas[1]

    for i, ativo in enumerate(ativos):
        feature.loc[(ativo, data_boa)] = float(i)
        retorno.loc[(ativo, data_boa)] = float(i)
    feature.loc[(ativos[0], data_ruim)] = 1.0
    feature.loc[(ativos[1], data_ruim)] = 2.0
    retorno.loc[(ativos[0], data_ruim)] = 2.0
    retorno.loc[(ativos[1], data_ruim)] = 1.0

    ic_mensal = scoring.calcular_ic_mensal(feature, retorno, minimo_ativos=5)

    assert ic_mensal.loc[data_boa] == pytest.approx(1.0)
    assert np.isnan(ic_mensal.loc[data_ruim])
    assert scoring.calcular_ic_spearman(feature, retorno, minimo_ativos=5) == ic_mensal.mean()


def test_pontuar_candidata_devolve_as_duas_metricas():
    feature = _serie_sintetica(n_ativos=6, n_meses=8, seed=0)
    retorno = feature**3

    resultado = scoring.pontuar_candidata(feature, retorno, minimo_ativos=5)

    assert isinstance(resultado, scoring.ScoreCandidata)
    assert resultado.ic_medio == pytest.approx(1.0)
    assert resultado.sharpe > 0


def _mercado_com_intruso():
    """3 meses, 3 membros com alvo; um 4º ativo sem alvo (não-membro) com
    feature extrema em todos os meses."""
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    indice = pd.MultiIndex.from_product([["A", "B", "C", "X"], datas], names=["ativo", "data"])
    # intruso com valor diferente por mês: dilui os pesos dos membros por um fator que muda mês a mês
    feature = pd.Series([-1, -1, 0, 0, 0, 1, 1, 1, -1, 50, 1, 10], index=indice, dtype=float)
    alvo = pd.Series([-0.02, -0.01, 0.0, 0.0, 0.01, 0.0, 0.03, 0.02, -0.01] + [np.nan] * 3, index=indice)
    return feature, alvo


def test_ic_e_sharpe_ignoram_linha_sem_alvo():
    feature, alvo = _mercado_com_intruso()
    sem_intruso = feature.drop("X", level="ativo")

    assert scoring.calcular_ic_spearman(feature, alvo, minimo_ativos=3) == pytest.approx(
        scoring.calcular_ic_spearman(sem_intruso, alvo, minimo_ativos=3)
    )
    assert scoring.calcular_sharpe_carteira(feature, alvo) == pytest.approx(
        scoring.calcular_sharpe_carteira(sem_intruso, alvo)
    )


def test_sharpe_de_feature_toda_nan_e_nan_sem_quebrar():
    """Modelo degenerado (previsão constante -> z-score NaN no mês todo) não
    pode derrubar o tuning: Sharpe NaN, que o tuning converte em -inf."""
    feature, alvo = _mercado_com_intruso()
    assert np.isnan(scoring.calcular_sharpe_carteira(feature * np.nan, alvo))
