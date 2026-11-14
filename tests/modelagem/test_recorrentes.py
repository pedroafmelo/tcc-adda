"""Testes de modelagem/recorrentes.py + rodar_walk_forward_sequencial: sinal
sintético forte precisa produzir IC positivo depois do walk-forward completo
com sequências -- prova a cadeia toda (sequências, treino, previsão,
pontuação) de ponta a ponta."""

from __future__ import annotations

import numpy as np
import pandas as pd
import torch

from modelagem import avaliacao, orquestracao, particao, recorrentes


def _painel_com_sinal(n_ativos=15, inicio="2015-01-01", n_meses=108, seed=0):
    ativos = [f"A{i}" for i in range(n_ativos)]
    datas = pd.date_range(inicio, periods=n_meses, freq="MS")
    index = pd.MultiIndex.from_product([ativos, datas], names=["ativo", "data"])
    rng = np.random.RandomState(seed)

    f0 = pd.Series(rng.standard_normal(len(index)), index=index)
    X = pd.DataFrame({"f_0": f0})
    y = pd.Series(f0 + 0.05 * rng.standard_normal(len(index)), index=index)
    return X, y, datas


def test_lstm_recupera_sinal_forte_via_walk_forward_sequencial():
    X, y, datas = _painel_com_sinal()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2023-12-31")

    previsoes = orquestracao.rodar_walk_forward_sequencial(
        recorrentes.prever_lstm, X, y, janelas, lookback=12
    )
    resultado = avaliacao.avaliar_previsoes(previsoes, y)

    assert resultado.ic_medio > 0.2


def test_gru_recupera_sinal_forte_via_walk_forward_sequencial():
    X, y, datas = _painel_com_sinal()
    janelas = particao.gerar_janelas_walk_forward(datas, "2022-01-01", "2023-12-31")

    previsoes = orquestracao.rodar_walk_forward_sequencial(
        recorrentes.prever_gru, X, y, janelas, lookback=12
    )
    resultado = avaliacao.avaliar_previsoes(previsoes, y)

    assert resultado.ic_medio > 0.2


def test_treinar_recorrente_e_reprodutivel_com_mesma_seed():
    rng = np.random.RandomState(0)
    seq_treino = rng.standard_normal((50, 6, 2)).astype("float32")
    y_treino = rng.standard_normal(50).astype("float32")
    seq_teste = rng.standard_normal((10, 6, 2)).astype("float32")

    pred_1 = recorrentes.prever_lstm(seq_treino, y_treino, seq_teste, seed=7)
    pred_2 = recorrentes.prever_lstm(seq_treino, y_treino, seq_teste, seed=7)

    np.testing.assert_allclose(pred_1, pred_2)


def test_rede_recorrente_lstm_e_gru_tem_shapes_de_saida_corretos():
    torch.manual_seed(0)
    x = torch.randn(4, 6, 3)

    for tipo in ("lstm", "gru"):
        modelo = recorrentes.RedeRecorrente(n_features=3, hidden_size=8, tipo=tipo)
        saida = modelo(x)
        assert saida.shape == (4,)
