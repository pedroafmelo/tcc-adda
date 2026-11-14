"""Laço de walk-forward genérico -- funciona pra qualquer modelo (RF/
XGBoost/LSTM/GRU) que respeite a interface
`modelo_fn(X_treino, y_treino, X_teste) -> pd.Series`. Isola a única parte
que muda de um modelo pro outro (como treinar/prever), reaproveitando o
mesmo split (modelagem/particao.py) e a mesma pontuação
(modelagem/avaliacao.py) pros 4 modelos."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from modelagem import dados, particao, sequencias
from modelagem.particao import JanelaWalkForward

ModeloFn = Callable[[pd.DataFrame, pd.Series, pd.DataFrame], pd.Series]
ModeloSequencialFn = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]


def rodar_walk_forward(
    modelo_fn: ModeloFn, X: pd.DataFrame, y: pd.Series, janelas: list[JanelaWalkForward]
) -> pd.Series:
    """Treina e prevê em cada janela (expanding), descartando linhas com
    qualquer feature/alvo nulo -- mesmo conjunto de linhas válidas em treino
    e teste, pros 4 modelos serem comparáveis entre si. Concatena as
    previsões de todos os folds numa única série cobrindo a janela de
    avaliação inteira."""
    previsoes = []
    for janela in janelas:
        X_treino, y_treino, X_teste, y_teste = particao.dividir_treino_teste(X, y, janela)
        X_treino, y_treino = dados.linhas_completas(X_treino, y_treino)
        X_teste, y_teste = dados.linhas_completas(X_teste, y_teste)
        if X_treino.empty or X_teste.empty:
            continue
        previsoes.append(modelo_fn(X_treino, y_treino, X_teste))

    return pd.concat(previsoes).sort_index()


def rodar_walk_forward_sequencial(
    modelo_fn: ModeloSequencialFn,
    X: pd.DataFrame,
    y: pd.Series,
    janelas: list[JanelaWalkForward],
    lookback: int,
) -> pd.Series:
    """Equivalente a `rodar_walk_forward`, mas pra LSTM/GRU: monta as
    sequências uma única vez (modelagem/sequencias.py) e usa a mesma máscara
    de treino/teste por data em cada fold -- constrói o histórico de cada
    janela olhando pro X completo, não só pro recorte do fold (senão os
    primeiros meses de cada ano de teste não teriam os `lookback` meses
    anteriores disponíveis)."""
    seqs, alvos, indice = sequencias.construir_sequencias(X, y, lookback)
    datas = indice.get_level_values("data")

    previsoes = []
    rotulos = []
    for janela in janelas:
        mask_treino, mask_teste = particao.mascaras_treino_teste(datas, janela)
        if not mask_treino.any() or not mask_teste.any():
            continue
        pred = modelo_fn(seqs[mask_treino], alvos[mask_treino], seqs[mask_teste])
        previsoes.append(np.asarray(pred))
        rotulos.append(indice[mask_teste])

    indice_final = rotulos[0]
    for extra in rotulos[1:]:
        indice_final = indice_final.append(extra)

    return pd.Series(np.concatenate(previsoes), index=indice_final).sort_index()
