"""Testes de alocacao/black_litterman.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alocacao import black_litterman


def _cenario_simples():
    # A0 e A1 correlacionados positivamente (Sigma_A0A1 = 0.02 > 0)
    sigma = pd.DataFrame(
        {"A0": [0.04, 0.02], "A1": [0.02, 0.09]},
        index=["A0", "A1"],
    )
    pi = pd.Series({"A0": 0.05, "A1": 0.03})
    return sigma, pi


def test_sem_views_posterior_e_igual_ao_prior():
    sigma, pi = _cenario_simples()
    q = pd.Series(dtype=float)
    omega = pd.Series(dtype=float)

    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau=0.05)

    np.testing.assert_allclose(posterior.values, pi.values, atol=1e-9)


def test_view_com_confianca_altissima_domina_o_prior():
    sigma, pi = _cenario_simples()
    q = pd.Series({"A0": 0.20})
    omega = pd.Series({"A0": 1e-8})  # confianca extrema na view

    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau=0.05)

    assert posterior["A0"] == pytest.approx(0.20, abs=1e-3)


def test_ativo_sem_view_e_afetado_via_covariancia_com_ativo_com_view():
    sigma, pi = _cenario_simples()
    q = pd.Series({"A0": 0.20})  # bem acima do prior de A0 (0.05)
    omega = pd.Series({"A0": 0.01})

    posterior, _ = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau=0.05)

    # A1 nao tem view, mas e correlacionado com A0 -- como a view de A0 e
    # bem mais alta que o prior dele, A1 deveria subir tambem (efeito de
    # "espalhamento" via covariancia -- regressao do caso real do ASAI3)
    assert posterior["A1"] > pi["A1"]


def test_posterior_bate_com_formula_calculada_direto_via_numpy():
    sigma, pi = _cenario_simples()
    q = pd.Series({"A0": 0.20})
    omega = pd.Series({"A0": 0.01})
    tau = 0.05

    posterior, m = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau)

    tau_sigma_inv = np.linalg.inv(tau * sigma.values)
    precisao_views = np.array([1 / 0.01, 0.0])  # so A0 tem view
    m_inv_esperado = tau_sigma_inv + np.diag(precisao_views)
    m_esperado = np.linalg.inv(m_inv_esperado)
    q_sobre_omega = np.array([0.20 / 0.01, 0.0])
    posterior_esperado = m_esperado @ (tau_sigma_inv @ pi.values + q_sobre_omega)

    np.testing.assert_allclose(posterior.values, posterior_esperado)
    np.testing.assert_allclose(m.values, m_esperado)


def test_m_e_simetrica_e_tem_o_mesmo_index_de_sigma():
    sigma, pi = _cenario_simples()
    q = pd.Series({"A0": 0.20})
    omega = pd.Series({"A0": 0.01})

    _, m = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau=0.05)

    np.testing.assert_allclose(m.values, m.values.T)
    assert list(m.index) == list(sigma.index)
    assert list(m.columns) == list(sigma.index)
