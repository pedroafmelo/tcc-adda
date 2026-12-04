"""Testes de alocacao/views.py."""

from __future__ import annotations

import numpy as np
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


def _mes_com_tres_ativos(previsoes_brutas):
    data = pd.Timestamp("2022-01-01")
    indice = pd.MultiIndex.from_product([["A", "B", "C"], [data]], names=["ativo", "data"])
    previsoes = pd.Series(previsoes_brutas, index=indice)
    ativos = pd.Index(["A", "B", "C"])
    sigma = pd.DataFrame(np.diag([0.04, 0.09, 0.16]), index=ativos, columns=ativos)  # vol 0,2 / 0,3 / 0,4
    pi = pd.Series(0.01, index=ativos)
    return previsoes, data, ativos, sigma, pi


def test_views_calibradas_seguem_grinold_kahn_e_ignoram_o_nivel_bruto():
    """Q = Π + IC·σ·z: o nível (viés) e a escala crua da previsão somem; só
    a posição relativa no mês importa."""
    previsoes, data, ativos, sigma, pi = _mes_com_tres_ativos([0.10, 0.20, 0.30])  # z = -1, 0, 1

    q = views.views_calibradas(previsoes, data, ativos, sigma, pi, ic=0.05)

    assert q.loc[["A", "B", "C"]].tolist() == pytest.approx([0.01 - 0.05 * 0.2, 0.01, 0.01 + 0.05 * 0.4])


def test_views_calibradas_sem_informacao_nao_geram_view_nenhuma():
    """Sem informação (IC <= 0, IC indefinido ou previsão sem dispersão) não
    há view: uma view igual ao prior ainda reduziria a incerteza dos ativos com
    previsão e inclinaria a carteira na direção deles."""
    previsoes, data, ativos, sigma, pi = _mes_com_tres_ativos([0.10, 0.20, 0.30])
    assert views.views_calibradas(previsoes, data, ativos, sigma, pi, ic=-0.02).empty
    assert views.views_calibradas(previsoes, data, ativos, sigma, pi, ic=float("nan")).empty

    constantes, *_ = _mes_com_tres_ativos([0.05, 0.05, 0.05])  # previsão sem dispersão
    assert views.views_calibradas(constantes, data, ativos, sigma, pi, ic=0.05).empty


def test_views_calibradas_usam_a_volatilidade_informada():
    """Com `volatilidade` (ex.: a residual), ela entra no lugar da raiz da diagonal de Σ."""
    previsoes, data, ativos, sigma, pi = _mes_com_tres_ativos([0.10, 0.20, 0.30])  # z = -1, 0, 1
    residual = pd.Series([0.1, 0.15, 0.2], index=ativos)

    q = views.views_calibradas(previsoes, data, ativos, sigma, pi, ic=0.05, volatilidade=residual)

    assert q.loc[["A", "B", "C"]].tolist() == pytest.approx([0.01 - 0.05 * 0.1, 0.01, 0.01 + 0.05 * 0.2])
