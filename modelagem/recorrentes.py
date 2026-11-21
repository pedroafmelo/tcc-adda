"""Passo 7 e 8 da Etapa 3: LSTM e GRU -- arquitetura simples (1 camada
recorrente + cabeça linear no último timestep), sem exagerar em complexidade
dado o tamanho da amostra (etapa_3.md seção 3). Interface (seq_treino,
y_treino, seq_teste) -> array de previsões, pra rodar através de
modelagem/orquestracao.py::rodar_walk_forward_sequencial -- mesma convenção
usada pelas árvores em modelagem/arvores.py."""

from __future__ import annotations

import numpy as np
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
) -> RedeRecorrente:
    """Treino em mini-lotes embaralhados (Adam, MSE): cada época percorre o
    conjunto inteiro em lotes de `tamanho_lote`, um passo de ajuste por lote.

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

    modelo.train()
    for _ in range(epocas):
        ordem = torch.randperm(len(X), generator=gerador)
        for inicio in range(0, len(X), tamanho_lote):
            lote = ordem[inicio : inicio + tamanho_lote]
            otimizador.zero_grad()
            perda = perda_fn(modelo(X[lote]), y[lote])
            perda.backward()
            otimizador.step()

    return modelo


def prever_recorrente(modelo: RedeRecorrente, seq_teste: np.ndarray) -> np.ndarray:
    modelo.eval()
    with torch.no_grad():
        X = torch.tensor(seq_teste, dtype=torch.float32)
        return modelo(X).numpy()


def prever_lstm(
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    seq_teste: np.ndarray,
    seed: int = 42,
    **hiperparametros,
) -> np.ndarray:
    modelo = treinar_recorrente("lstm", seq_treino, y_treino, seed=seed, **hiperparametros)
    return prever_recorrente(modelo, seq_teste)


def prever_gru(
    seq_treino: np.ndarray,
    y_treino: np.ndarray,
    seq_teste: np.ndarray,
    seed: int = 42,
    **hiperparametros,
) -> np.ndarray:
    modelo = treinar_recorrente("gru", seq_treino, y_treino, seed=seed, **hiperparametros)
    return prever_recorrente(modelo, seq_teste)
