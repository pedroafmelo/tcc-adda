"""Passo 7 e 8 da Etapa 3: LSTM e GRU -- arquitetura simples (1 camada
recorrente + cabeça linear no último timestep), sem exagerar em complexidade
dado o tamanho da amostra (etapa_3.md seção 3). Interface (seq_treino,
y_treino, seq_teste) -> array de previsões, pra rodar através de
modelagem/orquestracao.py::rodar_walk_forward_sequencial -- mesma convenção
usada pelas árvores em modelagem/arvores.py."""

from __future__ import annotations

import math
from typing import Callable

import numpy as np
import pandas as pd
import torch
from torch import nn


class RedeRecorrente(nn.Module):
    """Uma camada LSTM ou GRU seguida de uma cabeça linear aplicada ao estado
    oculto do último timestep -- prevê um único score por sequência."""

    def __init__(self, n_features: int, hidden_size: int = 16, tipo: str = "lstm"):
        super().__init__()
        classe = nn.LSTM if tipo == "lstm" else nn.GRU
        self.rnn = classe(input_size=n_features, hidden_size=hidden_size, batch_first=True)
        self.cabeca = nn.Linear(hidden_size, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        saida, _ = self.rnn(x)
        ultimo_estado = saida[:, -1, :]
        return self.cabeca(ultimo_estado).squeeze(-1)


def treinar_recorrente(
    tipo: str,
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    seed: int = 42,
    epocas: int = 30,
    taxa_aprendizado: float = 1e-3,
    hidden_size: int = 16,
    tamanho_lote: int = 256,
    passos_max: int | None = None,
    fim_de_epoca: Callable[[RedeRecorrente], bool] | None = None,
) -> RedeRecorrente:
    """Treino em mini-lotes embaralhados (Adam, MSE): cada época percorre o
    conjunto inteiro em lotes de `tamanho_lote`, um passo de ajuste por lote.
    `passos_max` corta o treino nesse número de passos do otimizador;
    `fim_de_epoca(modelo)` roda ao fim de cada época e devolve True para parar
    (early stopping). Sem os dois, o treino é o da v5.

    Correção de bug (2026-11-21): antes era UM passo por época com o conjunto
    inteiro -- com 20–50 épocas a rede mal saía da inicialização aleatória
    (previsões 0,98 correlacionadas com as de uma rede sem treino)."""
    torch.manual_seed(seed)
    gerador = torch.Generator().manual_seed(seed)
    n_features = seq_treino.shape[2]
    modelo = RedeRecorrente(n_features, hidden_size=hidden_size, tipo=tipo)

    X = torch.tensor(seq_treino, dtype=torch.float32)
    y = torch.tensor(y_treino, dtype=torch.float32)

    otimizador = torch.optim.Adam(modelo.parameters(), lr=taxa_aprendizado)
    perda_fn = nn.MSELoss()

    passos = 0
    modelo.train()
    for _ in range(epocas):
        ordem = torch.randperm(len(X), generator=gerador)
        for inicio in range(0, len(X), tamanho_lote):
            if passos_max is not None and passos >= passos_max:
                return modelo
            lote = ordem[inicio : inicio + tamanho_lote]
            otimizador.zero_grad()
            perda = perda_fn(modelo(X[lote]), y[lote])
            perda.backward()
            otimizador.step()
            passos += 1
        if fim_de_epoca is not None and fim_de_epoca(modelo):
            break
        modelo.train()

    return modelo


# E* de cada treino com early stopping (tipo, semente, ano de teste, hiperparâmetros) -- a seleção grava em disco
EPOCAS_ESCOLHIDAS: list[dict] = []


def treinar_com_parada(
    tipo: str,
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    datas_treino: pd.Index,
    seed: int = 42,
    epocas_max: int = 100,
    paciencia: int = 5,
    meses_validacao: int = 24,
    **hiperparametros,
) -> RedeRecorrente:
    """Early stopping (v6; Gu, Kelly & Xiu 2020): validação interna = os últimos
    `meses_validacao` meses de rótulo do treino. Treina no resto até `epocas_max`
    épocas, mede o MSE na validação interna a cada época e para depois de
    `paciencia` épocas sem melhora estrita. E* = época de menor MSE. Retreina
    no treino inteiro pelo MESMO número de passos do otimizador que E* épocas
    deram no treino interno (Goodfellow et al. 2016, Alg. 7.2) -- mais épocas
    com mais dados passariam do ponto escolhido."""
    datas_treino = pd.DatetimeIndex(datas_treino)
    inicio_validacao = datas_treino.max() - pd.DateOffset(months=meses_validacao - 1)
    interno = np.asarray(datas_treino < inicio_validacao)
    if interno.all() or not interno.any():
        raise ValueError(f"treino interno ou validação interna vazios (início da validação {inicio_validacao.date()})")

    X_val, y_val = seq_treino[~interno], y_treino[~interno]
    mse: list[float] = []

    def fim_de_epoca(modelo: RedeRecorrente) -> bool:
        erro = float(np.mean((prever_recorrente(modelo, X_val) - y_val) ** 2))
        mse.append(erro if np.isfinite(erro) else np.inf)  # época que diverge nunca é a melhor
        return len(mse) - 1 - int(np.argmin(mse)) >= paciencia  # argmin = 1ª ocorrência: melhora estrita

    treinar_recorrente(tipo, seq_treino[interno], y_treino[interno], seed=seed, epocas=epocas_max,
                       fim_de_epoca=fim_de_epoca, **hiperparametros)
    epoca_otima = int(np.argmin(mse)) + 1
    lote = hiperparametros.get("tamanho_lote", 256)
    passos = epoca_otima * math.ceil(interno.sum() / lote)
    EPOCAS_ESCOLHIDAS.append({"tipo": tipo, "semente": seed, "ano_teste": datas_treino.max().year + 1,
                              "n_treino": len(seq_treino), "epoca_otima": epoca_otima, **hiperparametros})
    return treinar_recorrente(tipo, seq_treino, y_treino, seed=seed, epocas=math.ceil(passos / math.ceil(len(seq_treino) / lote)),
                              passos_max=passos, **hiperparametros)


def prever_recorrente(modelo: RedeRecorrente, seq_teste: np.ndarray) -> np.ndarray:
    modelo.eval()
    with torch.no_grad():
        X = torch.tensor(seq_teste, dtype=torch.float32)
        return modelo(X).numpy()


def _prever(tipo, seq_treino, y_treino, seq_teste, seed, parar_cedo, datas_treino, hiperparametros) -> np.ndarray:
    """`parar_cedo` = parâmetros do early stopping (v6: {epocas_max, paciencia,
    meses_validacao}) e exige `datas_treino`; None = número fixo de épocas (v5)."""
    if parar_cedo is None:
        modelo = treinar_recorrente(tipo, seq_treino, y_treino, seed=seed, **hiperparametros)
    else:
        modelo = treinar_com_parada(tipo, seq_treino, y_treino, datas_treino, seed=seed, **parar_cedo, **hiperparametros)
    return prever_recorrente(modelo, seq_teste)


def prever_lstm(
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    seq_teste: np.ndarray,
    seed: int = 42,
    parar_cedo: dict | None = None,
    datas_treino: pd.Index | None = None,
    **hiperparametros,
) -> np.ndarray:
    return _prever("lstm", seq_treino, y_treino, seq_teste, seed, parar_cedo, datas_treino, hiperparametros)


def prever_gru(
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    seq_teste: np.ndarray,
    seed: int = 42,
    parar_cedo: dict | None = None,
    datas_treino: pd.Index | None = None,
    **hiperparametros,
) -> np.ndarray:
    return _prever("gru", seq_treino, y_treino, seq_teste, seed, parar_cedo, datas_treino, hiperparametros)
