"""Pontuação das previsões de um modelo (RF/XGBoost/LSTM/GRU): reaproveita o
mesmo IC de Spearman + Sharpe dólar-neutro da Etapa 2 (mega_brain/scoring.py)
-- agora aplicado ao score do modelo inteiro, concatenado de todos os folds
de teste do walk-forward, em vez de a uma feature isolada. Também expõe o
desvio-padrão do IC mensal (estabilidade), pedido explícito do
.claude/etapa_3.md seção 3."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mega_brain import contract, scoring


@dataclass(frozen=True)
class ResultadoModelo:
    ic_medio: float
    ic_std: float
    sharpe: float
    ic_mensal: pd.Series


def avaliar_previsoes(previsoes: pd.Series, retorno_futuro: pd.Series) -> ResultadoModelo:
    """`previsoes` é a saída bruta do modelo (um score por (ativo, data), só
    nos meses de teste dos folds de walk-forward concatenados). Normaliza
    cross-sectionalmente antes de pontuar -- pro modelo só precisar acertar o
    RANKING dentro do mês, mesma convenção usada pras candidatas. Linhas sem
    alvo (não-membros do índice) saem ANTES de normalizar."""
    previsoes = previsoes[retorno_futuro.reindex(previsoes.index).notna()]
    normalizado = contract.normalizar_cross_sectional(previsoes)
    retorno_alinhado = retorno_futuro.loc[normalizado.index]

    ic_mensal = scoring.calcular_ic_mensal(normalizado, retorno_alinhado)
    sharpe = scoring.calcular_sharpe_carteira(normalizado, retorno_alinhado)

    return ResultadoModelo(
        ic_medio=ic_mensal.mean(),
        ic_std=ic_mensal.std(),
        sharpe=sharpe,
        ic_mensal=ic_mensal,
    )
