"""Testes de modelagem/sequencias.py."""

from __future__ import annotations

import numpy as np
import pandas as pd

from modelagem import sequencias


def _painel(n_ativos=3, n_meses=15):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range("2020-01-01", periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(0)
    X = pd.DataFrame({"f_0": rng.standard_normal(len(index))}, index=index)
    y = pd.Series(rng.standard_normal(len(index)), index=index)
    return X, y, ativos, datas


def test_construir_sequencias_shape_e_quantidade():
    X, y, ativos, datas = _painel(n_ativos=3, n_meses=15)
    lookback = 12

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, lookback)

    # cada ativo tem 15 meses -> 15 - 12 + 1 = 4 janelas válidas por ativo
    assert seqs.shape == (3 * 4, 12, 1)
    assert len(alvos) == 3 * 4
    assert len(indice) == 3 * 4


def test_construir_sequencias_rotulo_e_o_ultimo_mes_da_janela():
    X, y, ativos, datas = _painel(n_ativos=1, n_meses=12)
    lookback = 12

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, lookback)

    assert len(indice) == 1  # só uma janela possível com 12 meses e lookback 12
    assert indice[0] == (ativos[0], datas[-1])
    assert alvos[0] == pd.Series(y).xs(ativos[0], level="ativo").iloc[-1]


def test_construir_sequencias_descarta_ativo_com_historico_curto():
    X, y, ativos, datas = _painel(n_ativos=1, n_meses=5)
    lookback = 12

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, lookback)

    assert len(indice) == 0
    assert seqs.shape == (0, 12, 1)


def test_construir_sequencias_preenche_nan_isolado_com_ffill():
    # regressao da Etapa 5: normalizar_cross_sectional pode devolver NaN pro
    # mes inteiro quando o desvio padrao cross-sectional daquele mes e zero
    # (achado real com f_45/f_50 do DSPy) -- um NaN isolado, com valor
    # anterior disponivel, deve ser preenchido (ffill), nao descartar a janela
    X, y, ativos, datas = _painel(n_ativos=1, n_meses=12)
    valor_anterior = X.iloc[2].copy()
    X.iloc[3] = np.nan  # NaN dentro da única janela possível

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, 12)

    assert len(indice) == 1
    np.testing.assert_allclose(seqs[0, 3], valor_anterior.to_numpy())


def test_construir_sequencias_descarta_janela_com_nan_sem_valor_anterior():
    # NaN no primeiro mes do historico do ativo -- ffill nao tem valor
    # passado pra repetir, a janela continua sendo descartada
    X, y, ativos, datas = _painel(n_ativos=1, n_meses=12)
    X.iloc[0] = np.nan

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, 12)

    assert len(indice) == 0


def test_construir_sequencias_alvo_nan_tambem_descarta_a_janela():
    X, y, ativos, datas = _painel(n_ativos=1, n_meses=12)
    y.iloc[-1] = np.nan  # NaN no alvo do único mês possível

    seqs, alvos, indice = sequencias.construir_sequencias(X, y, 12)

    assert len(indice) == 0
