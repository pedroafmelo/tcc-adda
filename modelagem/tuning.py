"""Tuning leve de hiperparâmetros -- só em JANELA_TUNING (walk-forward anual
2016–2021), nunca na janela de avaliação, pra não vazar informação da janela
onde os resultados finais são reportados. Grid search pequeno, mesma métrica
de aceitação da Etapa 2 (ic_medio + sharpe sobre as previsões dos folds
concatenadas). LSTM e GRU usam a mesma grade (tunar_recorrente)."""

from __future__ import annotations

from functools import partial
from itertools import product

import pandas as pd

from modelagem import arvores, avaliacao, dados, orquestracao, particao, recorrentes

JANELA_TUNING = ("2016-01-01", "2021-12-31")


def _score(previsoes: pd.Series, y: pd.Series, panel: pd.DataFrame, restringir: bool) -> float:
    if restringir:
        previsoes = dados.filtrar_membros_ibov(previsoes, panel)
    resultado = avaliacao.avaliar_previsoes(previsoes, y)
    if pd.isna(resultado.ic_medio) or pd.isna(resultado.sharpe):
        return float("-inf")
    return resultado.ic_medio + resultado.sharpe


def tunar_xgboost(
    X: pd.DataFrame,
    y: pd.Series,
    panel: pd.DataFrame,
    restringir_membros_ibov: bool = True,
    grade: dict | None = None,
) -> tuple[dict, float]:
    """Devolve (melhores_hiperparametros, score) -- score é ic_medio+sharpe
    médio dos folds de tuning (2020, 2021)."""
    grade = grade or {
        "max_depth": [2, 3, 4],
        "learning_rate": [0.03, 0.05, 0.1],
        "n_estimators": [200, 300],
    }
    datas = X.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *JANELA_TUNING, treino_minimo_anos=2)

    melhor_score, melhor_params = float("-inf"), None
    for max_depth, learning_rate, n_estimators in product(*grade.values()):
        params = {
            "max_depth": max_depth,
            "learning_rate": learning_rate,
            "n_estimators": n_estimators,
        }
        modelo_fn = partial(arvores.prever_xgboost, **params)
        previsoes = orquestracao.rodar_walk_forward(modelo_fn, X, y, janelas)
        score = _score(previsoes, y, panel, restringir_membros_ibov)
        if score > melhor_score:
            melhor_score, melhor_params = score, params

    return melhor_params, melhor_score


def tunar_random_forest(
    X: pd.DataFrame,
    y: pd.Series,
    panel: pd.DataFrame,
    restringir_membros_ibov: bool = True,
    grade: dict | None = None,
) -> tuple[dict, float]:
    """Devolve (melhores_hiperparametros, score) -- mesmo protocolo de
    `tunar_xgboost` (Etapa 5: representantes de Baseline/Structured)."""
    grade = grade or {
        "n_estimators": [200, 300],
        "max_depth": [3, 5, 7],
        "min_samples_leaf": [10, 20, 30],
    }
    datas = X.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *JANELA_TUNING, treino_minimo_anos=2)

    melhor_score, melhor_params = float("-inf"), None
    for n_estimators, max_depth, min_samples_leaf in product(*grade.values()):
        params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "min_samples_leaf": min_samples_leaf,
        }
        modelo_fn = partial(arvores.prever_random_forest, **params)
        previsoes = orquestracao.rodar_walk_forward(modelo_fn, X, y, janelas)
        score = _score(previsoes, y, panel, restringir_membros_ibov)
        if score > melhor_score:
            melhor_score, melhor_params = score, params

    return melhor_params, melhor_score


def tunar_recorrente(
    X: pd.DataFrame,
    y: pd.Series,
    panel: pd.DataFrame,
    tipo: str,
    lookback: int = 12,
    restringir_membros_ibov: bool = True,
    grade: dict | None = None,
) -> tuple[dict, float]:
    # épocas = passadas completas pelos dados em mini-lotes (desde a correção
    # do sub-treino); o tamanho do lote é hiperparâmetro como os demais
    grade = grade or {
        "hidden_size": [8, 16, 32],
        "taxa_aprendizado": [1e-3, 3e-3],
        "epocas": [10, 30, 100],
        "tamanho_lote": [64, 256],
    }
    datas = X.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *JANELA_TUNING, treino_minimo_anos=2)

    melhor_score, melhor_params = float("-inf"), None
    for valores in product(*grade.values()):
        params = dict(zip(grade.keys(), valores))
        # resolvido na hora (não no import) pra LSTM e GRU usarem a mesma grade
        prever = recorrentes.prever_lstm if tipo == "lstm" else recorrentes.prever_gru
        modelo_fn = partial(prever, **params)
        previsoes = orquestracao.rodar_walk_forward_sequencial(modelo_fn, X, y, janelas, lookback)
        score = _score(previsoes, y, panel, restringir_membros_ibov)
        if score > melhor_score:
            melhor_score, melhor_params = score, params

    return melhor_params, melhor_score
