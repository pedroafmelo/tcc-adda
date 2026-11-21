"""Testes de alocacao/markowitz.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alocacao import markowitz


def _cenario_dois_ativos():
    mu = pd.Series({"A0": 0.05, "A1": 0.01})
    sigma = pd.DataFrame(
        {"A0": [0.04, 0.01], "A1": [0.01, 0.04]}, index=["A0", "A1"]
    )
    return mu, sigma


def test_pesos_somam_um():
    mu, sigma = _cenario_dois_ativos()
    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5)
    assert w.sum() == pytest.approx(1.0)


def test_pesos_nao_sao_negativos_long_only():
    mu, sigma = _cenario_dois_ativos()
    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5)
    assert (w >= -1e-8).all()


def test_ativo_com_maior_retorno_recebe_mais_peso():
    mu, sigma = _cenario_dois_ativos()
    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5)
    assert w["A0"] > w["A1"]


def test_peso_maximo_limita_concentracao_num_unico_ativo():
    # sem teto, A0 fica com 76,7% (ver teste acima) -- com peso_maximo=0.6,
    # o excesso tem que ser redistribuido pro resto (A1), sum ainda = 1
    mu, sigma = _cenario_dois_ativos()
    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5, peso_maximo=0.6)

    assert w["A0"] == pytest.approx(0.6, abs=1e-6)
    assert w["A1"] == pytest.approx(0.4, abs=1e-6)
    assert w.sum() == pytest.approx(1.0)


def test_peso_maximo_default_nao_muda_o_comportamento_atual():
    # peso_maximo tem que ser opt-in -- sem passar nada, comportamento igual
    # ao de antes (bounds (0, 1), sem teto de fato)
    mu, sigma = _cenario_dois_ativos()
    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5)

    assert w["A0"] == pytest.approx(0.766667, abs=1e-5)


def test_bate_com_solucao_analitica_quando_ela_ja_e_factivel():
    # caso especial: sem restricoes, w* = (1/delta) * Sigma^-1 * mu -- se
    # esse resultado ja for factivel (soma 1, tudo >= 0), o otimizador
    # restrito precisa devolver exatamente essa solucao
    mu = pd.Series({"A0": 0.1, "A1": 0.1})
    sigma = pd.DataFrame({"A0": [0.04, 0.0], "A1": [0.0, 0.04]}, index=["A0", "A1"])
    delta = 5.0

    w = markowitz.otimizar_pesos(mu, sigma, delta)

    w_analitico = (1 / delta) * np.linalg.inv(sigma.values) @ mu.values
    np.testing.assert_allclose(w.values, w_analitico, atol=1e-6)
    np.testing.assert_allclose(w.values, [0.5, 0.5], atol=1e-6)


def test_encontra_o_otimo_exato_em_matriz_mal_condicionada():
    """Regressão: o SLSQP parava longe do ótimo (e dizia "sucesso") quando a
    covariância tem direções de risco quase zero -- a superfície fica plana
    demais. Com mu = delta*Sigma*w_alvo e w_alvo interior, o ótimo é w_alvo."""
    rng = np.random.RandomState(0)
    n = 40
    fatores = rng.standard_normal((n, 3)) * 0.05
    sigma_arr = fatores @ fatores.T + np.diag(np.full(n, 1e-7))  # quase singular
    ativos = [f"A{i}" for i in range(n)]
    sigma = pd.DataFrame(sigma_arr, index=ativos, columns=ativos)
    w_alvo = pd.Series(rng.dirichlet(np.ones(n)), index=ativos)
    mu = sigma.dot(w_alvo) * 2.5

    w = markowitz.otimizar_pesos(mu, sigma, delta=2.5)

    assert w.values == pytest.approx(w_alvo.values, abs=1e-4)
