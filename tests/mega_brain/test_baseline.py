"""Testes do baseline (mega_brain/baseline.py) -- features manuais
clássicas, sem LLM. Painéis sintéticos, sem depender dos arquivos reais em
data/raw (mesmo padrão de test_painel.py/test_validation.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mega_brain import baseline


def _painel(colunas: dict, n_meses: int = 15, ativos: tuple = ("A", "B")) -> pd.DataFrame:
    datas = pd.date_range("2020-01-31", periods=n_meses, freq="ME")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    return pd.DataFrame(colunas, index=index)


def test_momentum_preco_bate_com_calculo_manual_e_nao_mistura_ativos():
    # preço cresce 1 por mês, igual pros dois ativos, começando em pontos
    # diferentes -- se misturasse ativo, o primeiro mês de B "herdaria"
    # histórico de A.
    preco_a = np.arange(1, 16, dtype=float)
    preco_b = np.arange(101, 116, dtype=float)
    panel = _painel({"preco": np.concatenate([preco_a, preco_b])})

    resultado = baseline.momentum_preco(panel)

    assert isinstance(resultado, pd.Series)
    assert resultado.index.equals(panel.index)
    # 12 primeiros meses de cada ativo não têm histórico suficiente (shift(12))
    assert resultado.loc["A"].iloc[:12].isna().all()
    assert resultado.loc["B"].iloc[:12].isna().all()
    # mês 13 (índice 12): preco(t-1)/preco(t-12) - 1
    esperado_a = preco_a[11] / preco_a[0] - 1
    assert resultado.loc["A"].iloc[12] == pytest.approx(esperado_a)
    esperado_b = preco_b[11] / preco_b[0] - 1
    assert resultado.loc["B"].iloc[12] == pytest.approx(esperado_b)


def test_value_earnings_yield_inverte_p_l():
    panel = _painel({"p_l": [10.0, 5.0]}, n_meses=1)
    resultado = baseline.value_earnings_yield(panel)

    assert resultado.loc[("A", panel.index.get_level_values("data")[0])] == pytest.approx(0.1)


def test_value_earnings_yield_corta_outlier_para_nan():
    # p_l perto de zero faz o earnings yield explodir -- |EY| > 1 vira NaN
    panel = _painel({"p_l": [0.5, -0.3, 8.0]}, n_meses=3, ativos=("A",))
    resultado = baseline.value_earnings_yield(panel)

    assert isinstance(resultado, pd.Series)
    assert resultado.index.equals(panel.index)
    assert resultado.iloc[0:2].isna().all()  # |1/0.5|=2 e |1/-0.3|=3.33, ambos > 1
    assert resultado.iloc[2] == pytest.approx(0.125)  # 1/8 = 0.125, dentro do limite


def test_size_valor_mercado_e_maior_para_empresa_menor():
    panel = _painel({"valor_mercado": [1e6, 1e9]}, n_meses=1)
    resultado = baseline.size_valor_mercado(panel)

    assert isinstance(resultado, pd.Series)
    assert resultado.index.equals(panel.index)
    valor_empresa_pequena = resultado.iloc[0]
    valor_empresa_grande = resultado.iloc[1]
    assert valor_empresa_pequena > valor_empresa_grande


def test_qualidade_roe_corta_outlier_para_nan():
    panel = _painel({"roe": [150.0, -200.0, 15.0]}, n_meses=3, ativos=("A",))
    resultado = baseline.qualidade_roe(panel)

    assert isinstance(resultado, pd.Series)
    assert resultado.index.equals(panel.index)
    assert resultado.iloc[0:2].isna().all()
    assert resultado.iloc[2] == pytest.approx(15.0)


def test_variacao_atencao_ticker_e_relativa_e_imune_a_escala():
    """Substitui a "atenção bruta" (nível do SVI, que depende da normalização do
    Google pelo pico da janela): variação percentual mensal do Trends do ticker,
    por ativo. Partir de zero vira NaN, não infinito."""
    datas = pd.date_range("2020-01-01", periods=3, freq="MS")
    indice = pd.MultiIndex.from_product([["A", "B"], datas], names=["ativo", "data"])
    panel = pd.DataFrame({"trends_ticker": [10.0, 20.0, 40.0, 0.0, 5.0, 10.0]}, index=indice)
    sem_busca = pd.DataFrame({"trends_ticker": [0.0, 0.0, 4.0, 1.0, 1.0, 1.0]}, index=indice)

    resultado = baseline.variacao_atencao_ticker(panel)
    reescalado = baseline.variacao_atencao_ticker(panel.assign(trends_ticker=panel["trends_ticker"] * 3))

    assert resultado.index.equals(panel.index)
    assert resultado.loc["A"].tolist()[1:] == pytest.approx([1.0, 1.0])
    assert np.isnan(resultado.loc[("B", datas[1])])  # de 0 para 5: indefinido
    assert resultado.loc[("B", datas[2])] == pytest.approx(1.0)
    pd.testing.assert_series_equal(resultado, reescalado)
    # 0 -> 0 (sem busca medida nos dois meses) é variação nula, não NaN
    assert baseline.variacao_atencao_ticker(sem_busca).loc[("A", datas[1])] == 0.0
