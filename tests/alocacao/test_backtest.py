"""Testes de alocacao/backtest.py -- funções de retorno/turnover/Sharpe/
drawdown/custo, com dados sintéticos pequenos (sem depender do painel real)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alocacao import backtest


def _pesos_dois_meses():
    datas = pd.date_range("2022-01-01", periods=2, freq="MS")
    return pd.DataFrame(
        {"A0": [1.0, 0.4], "A1": [0.0, 0.6]}, index=datas
    )


def test_retorno_carteira_pondera_retorno_pelo_peso():
    pesos = _pesos_dois_meses()
    ativos = ["A0", "A1"]
    index = pd.MultiIndex.from_product([ativos, pesos.index], names=["ativo", "data"])
    retorno_futuro = pd.Series([0.10, 0.20, -0.05, 0.05], index=index)  # A0: .10,.20 | A1: -.05,.05

    ret = backtest.retorno_carteira(pesos, retorno_futuro)

    assert ret.iloc[0] == pytest.approx(1.0 * 0.10 + 0.0 * -0.05)
    assert ret.iloc[1] == pytest.approx(0.4 * 0.20 + 0.6 * 0.05)


def test_retorno_carteira_so_cobre_o_indice_de_pesos():
    # regressao: unstack/reindex tem que restringir ao índice de `pesos`,
    # não devolver a união com o histórico inteiro de retorno_futuro
    pesos = _pesos_dois_meses()
    ativos = ["A0", "A1"]
    datas_longas = pd.date_range("2010-01-01", periods=200, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas_longas], names=["ativo", "data"])
    retorno_futuro = pd.Series(0.01, index=index)

    ret = backtest.retorno_carteira(pesos, retorno_futuro)

    assert len(ret) == 2
    assert list(ret.index) == list(pesos.index)


def test_turnover_mensal_primeiro_mes_e_nan():
    pesos = _pesos_dois_meses()
    turnover = backtest.turnover_mensal(pesos)

    assert pd.isna(turnover.iloc[0])


def test_turnover_mensal_e_de_uma_perna():
    pesos = _pesos_dois_meses()
    turnover = backtest.turnover_mensal(pesos)

    # A0 caiu de 1.0 pra 0.4 (|Δ|=0.6), A1 subiu de 0.0 pra 0.6 (|Δ|=0.6):
    # girou 60% da carteira (vendeu 0.6, comprou 0.6) -- convenção de mercado
    assert turnover.iloc[1] == pytest.approx(0.6)


def test_sharpe_carteira_bate_com_conta_direta():
    datas = pd.date_range("2022-01-01", periods=4, freq="MS")
    retorno = pd.Series([0.02, -0.01, 0.03, 0.00], index=datas)
    cdi = pd.Series([0.01, 0.012, 0.011, 0.013], index=datas)

    sharpe = backtest.sharpe_carteira(retorno, cdi)

    # cdi_alinhado[t] = cdi[t+1] (retorno[t] cobre t->t+1, cdi[t] cobre
    # dentro do mês t -- ver comentário em sharpe_carteira); último mês fica
    # sem par (NaN) e cai fora da média.
    excedente_esperado = (retorno - cdi.shift(-1)).mean()
    esperado = excedente_esperado / retorno.std() * np.sqrt(12)
    assert sharpe == pytest.approx(esperado)


def test_sharpe_carteira_positivo_quando_retorno_bate_o_cdi_consistentemente():
    datas = pd.date_range("2022-01-01", periods=6, freq="MS")
    retorno = pd.Series([0.02, 0.03, 0.025, 0.02, 0.03, 0.025], index=datas)
    cdi = pd.Series(0.01, index=datas)

    assert backtest.sharpe_carteira(retorno, cdi) > 0


def test_drawdown_maximo_e_zero_quando_retorno_so_sobe():
    datas = pd.date_range("2022-01-01", periods=3, freq="MS")
    retorno = pd.Series([0.01, 0.02, 0.03], index=datas)

    assert backtest.drawdown_maximo(retorno) == pytest.approx(0.0)


def test_drawdown_maximo_captura_queda_do_pico():
    datas = pd.date_range("2022-01-01", periods=3, freq="MS")
    # acumulado: 1.10 -> 1.10*0.80=0.88 -> 0.88*1.00=0.88; pico=1.10, vale=0.88
    retorno = pd.Series([0.10, -0.20, 0.00], index=datas)

    dd = backtest.drawdown_maximo(retorno)

    assert dd == pytest.approx(0.88 / 1.10 - 1)


def test_retorno_liquido_de_custo_cobra_as_duas_pernas():
    datas = pd.date_range("2022-01-01", periods=2, freq="MS")
    retorno_bruto = pd.Series([0.05, 0.05], index=datas)
    turnover = pd.Series([np.nan, 1.0], index=datas)  # 1a perna: sem turnover (NaN)

    liquido = backtest.retorno_liquido_de_custo(retorno_bruto, turnover, custo_bps=0.0020)

    assert liquido.iloc[0] == pytest.approx(0.05)  # NaN de turnover -> custo 0
    # turnover 1.0 de uma perna = vendeu 100% e comprou 100%: 20 bps em cada perna
    assert liquido.iloc[1] == pytest.approx(0.05 - 2 * 1.0 * 0.0020)
