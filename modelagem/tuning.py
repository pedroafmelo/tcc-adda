"""Tuning leve de hiperparâmetros -- só na janela de descoberta (2019-2021),
nunca na de avaliação (2022-2024), pra não vazar informação da janela onde
os resultados finais são reportados. Grid search pequeno (poucas dezenas de
combinações), mesma métrica de aceitação usada na Etapa 2
(ic_medio + sharpe), reaproveitando a mesma infraestrutura de walk-forward
-- só os anos dos folds mudam (2020/2021 em vez de 2022/2023/2024)."""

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


def tunar_lstm(
    X: pd.DataFrame,
    y: pd.Series,
    panel: pd.DataFrame,
    lookback: int = 12,
    restringir_membros_ibov: bool = True,
    grade: dict | None = None,
) -> tuple[dict, float]:
    grade = grade or {
        "hidden_size": [8, 16, 32],
        "taxa_aprendizado": [1e-3, 3e-3],
        "epocas": [20, 30, 50],
    }
    datas = X.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *JANELA_TUNING, treino_minimo_anos=2)

    melhor_score, melhor_params = float("-inf"), None
    for hidden_size, taxa_aprendizado, epocas in product(*grade.values()):
        params = {
            "hidden_size": hidden_size,
            "taxa_aprendizado": taxa_aprendizado,
            "epocas": epocas,
        }
        modelo_fn = partial(recorrentes.prever_lstm, **params)
        previsoes = orquestracao.rodar_walk_forward_sequencial(modelo_fn, X, y, janelas, lookback)
        score = _score(previsoes, y, panel, restringir_membros_ibov)
        if score > melhor_score:
            melhor_score, melhor_params = score, params

    return melhor_params, melhor_score
