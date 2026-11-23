"""Testes de modelagem/avaliacao.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modelagem import avaliacao


def test_avaliar_previsoes_com_ranking_perfeito_da_ic_maximo():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2022-01-31", periods=4, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    retorno = pd.Series(rng.standard_normal(len(index)), index=index)
    previsoes = retorno.copy()  # previsão == retorno real: ranking perfeito

    resultado = avaliacao.avaliar_previsoes(previsoes, retorno)

    assert resultado.ic_medio == pytest.approx(1.0)
    assert resultado.sharpe > 0
    assert len(resultado.ic_mensal) == 4


def test_avaliar_previsoes_ic_std_mede_instabilidade():
    ativos = [f"A{i}" for i in range(6)]
    datas = pd.date_range("2022-01-31", periods=4, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    retorno = pd.Series(rng.standard_normal(len(index)), index=index)

    # previsão perfeita em 2 meses, invertida nos outros 2 -- IC bem instável
    previsoes = retorno.copy()
    mes_invertido = datas[[1, 3]]
    mask = previsoes.index.get_level_values("data").isin(mes_invertido)
    previsoes[mask] = -previsoes[mask]

    resultado = avaliacao.avaliar_previsoes(previsoes, retorno)

    assert resultado.ic_std > 1.0  # IC alterna entre +1 e -1


def test_avaliar_previsoes_so_usa_datas_das_previsoes():
    ativos = ["A", "B", "C", "D", "E", "F"]
    datas = pd.date_range("2022-01-31", periods=6, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    retorno = pd.Series(rng.standard_normal(len(index)), index=index)

    # só prevê os 2 primeiros meses (walk-forward parcial)
    previsoes = retorno[retorno.index.get_level_values("data").isin(datas[:2])]

    resultado = avaliacao.avaliar_previsoes(previsoes, retorno)

    assert len(resultado.ic_mensal) == 2


def test_avaliar_previsoes_ignora_linha_sem_alvo():
    """5 membros com alvo (mínimo do IC) + 1 não-membro X com previsão
    extrema e alvo NaN, diferente a cada mês."""
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    indice = pd.MultiIndex.from_product([["A", "B", "C", "D", "E", "X"], datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    previsoes = pd.Series(rng.normal(size=18), index=indice)
    alvo = pd.Series(rng.normal(scale=0.02, size=18), index=indice)
    previsoes.loc["X"] = [50.0, 1.0, 10.0]
    alvo.loc["X"] = np.nan

    com_intruso = avaliacao.avaliar_previsoes(previsoes, alvo)
    sem_intruso = avaliacao.avaliar_previsoes(previsoes.drop("X", level="ativo"), alvo)

    assert not np.isnan(sem_intruso.ic_medio)
    assert com_intruso.ic_medio == pytest.approx(sem_intruso.ic_medio)
    assert com_intruso.sharpe == pytest.approx(sem_intruso.sharpe)


def test_estatistica_t_do_ic_com_erro_robusto():
    """Sem autocorrelação, o t robusto (Newey-West) fica perto do t clássico
    média/(desvio/raiz(n)); com IC persistente ele fica menor (mais honesto)."""
    rng = np.random.RandomState(0)
    ic = pd.Series(0.03 + 0.1 * rng.standard_normal(400))
    t, p, n = avaliacao.estatistica_t_ic(ic)
    t_classico = ic.mean() / (ic.std() / np.sqrt(len(ic)))
    assert n == 400
    assert t == pytest.approx(t_classico, rel=0.15)
    assert 0 <= p <= 1

    persistente = pd.Series(np.repeat(0.03 + 0.1 * rng.standard_normal(100), 4))  # blocos de 4 meses iguais
    t_p, _, _ = avaliacao.estatistica_t_ic(persistente)
    assert t_p < persistente.mean() / (persistente.std() / np.sqrt(len(persistente)))
