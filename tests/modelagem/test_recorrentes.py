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


def test_prever_gru_aceita_hiperparametros():
    rng = np.random.RandomState(0)
    seq_treino, y_treino = rng.standard_normal((20, 12, 2)), rng.standard_normal(20)
    seq_teste = rng.standard_normal((5, 12, 2))

    previsao = recorrentes.prever_gru(seq_treino, y_treino, seq_teste, hidden_size=4, epocas=2, taxa_aprendizado=3e-3)

    assert previsao.shape == (5,)


def test_treino_supera_chute_da_media_e_acerta_o_nivel():
    """Regressão do bug de sub-treino (1 passo por época, lote = conjunto
    inteiro): a rede ficava praticamente na inicialização aleatória -- erro
    de treino pior que prever a média e nível médio deslocado."""
    rng = np.random.RandomState(0)
    seq = rng.standard_normal((3000, 12, 3)).astype(np.float32)
    y = 0.05 + 0.1 * seq[:, -1, 0] + 0.02 * rng.standard_normal(3000)

    for tipo in ("lstm", "gru"):
        modelo = recorrentes.treinar_recorrente(tipo, seq, y)
        previsao = recorrentes.prever_recorrente(modelo, seq)

        assert ((previsao - y) ** 2).mean() < 0.5 * ((y - y.mean()) ** 2).mean()
        assert abs(previsao.mean() - y.mean()) < 0.01
