"""Testes de alocacao/views.py."""

from __future__ import annotations

import pandas as pd
import pytest

from alocacao import views


def test_views_do_mes_so_usa_previsao_do_mes_de_data_corte():
    ativos = ["A0"]
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    previsoes = pd.Series([0.1, 0.2, 0.3], index=index)
    membros = pd.Index(["A0"])

    q = views.views_do_mes(previsoes, pd.Timestamp("2020-02-01"), membros)

    assert q["A0"] == pytest.approx(0.2)


def test_views_do_mes_exclui_membro_sem_previsao_do_modelo():
    # A1 eh investivel (esta em `membros`) mas o modelo nunca previu nada pra
    # ele -- nao pode aparecer em Q (regressao do caso real: LSTM cobre so
    # 75-81 de 143 ativos por mes, por causa do lookback de 12 meses)
    ativos = ["A0"]
    datas = pd.date_range("2020-01-01", periods=1, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    previsoes = pd.Series([0.1], index=index)
    membros = pd.Index(["A0", "A1"])

    q = views.views_do_mes(previsoes, pd.Timestamp("2020-01-01"), membros)

    assert set(q.index) == {"A0"}


def test_views_do_mes_exclui_ativo_previsto_mas_nao_investivel():
    # A1 tem previsao do modelo, mas nao esta em `membros` (nao eh membro
    # real do Ibov, ou nao passou no minimo de historico) -- nao pode
    # aparecer em Q mesmo tendo previsao
    ativos = ["A0", "A1"]
    datas = pd.date_range("2020-01-01", periods=1, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    previsoes = pd.Series([0.1, 0.2], index=index)
    membros = pd.Index(["A0"])

    q = views.views_do_mes(previsoes, pd.Timestamp("2020-01-01"), membros)

    assert set(q.index) == {"A0"}


def test_omega_das_views_e_tau_vezes_variancia_do_proprio_ativo():
    sigma = pd.DataFrame(
        {"A0": [0.04, 0.01], "A1": [0.01, 0.09]},
        index=["A0", "A1"],
    )
    q = pd.Series({"A0": 0.05, "A1": 0.02})

    omega = views.omega_das_views(sigma, q, tau=0.1)

    assert omega["A0"] == pytest.approx(0.1 * 0.04)
    assert omega["A1"] == pytest.approx(0.1 * 0.09)


def test_omega_das_views_restringe_aos_ativos_com_view():
    # A1 e A2 estao em Sigma (sao investiveis) mas so A0 tem view -- Omega
    # so pode ter entrada pra quem tem view de verdade
    sigma = pd.DataFrame(
        {"A0": [0.04, 0.0, 0.0], "A1": [0.0, 0.09, 0.0], "A2": [0.0, 0.0, 0.16]},
        index=["A0", "A1", "A2"],
    )
    q = pd.Series({"A0": 0.05})

    omega = views.omega_das_views(sigma, q)

    assert set(omega.index) == {"A0"}


def test_omega_das_views_usa_tau_default():
    sigma = pd.DataFrame({"A0": [0.04]}, index=["A0"])
    q = pd.Series({"A0": 0.05})

    omega = views.omega_das_views(sigma, q)

    assert omega["A0"] == pytest.approx(views.TAU * 0.04)
