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
