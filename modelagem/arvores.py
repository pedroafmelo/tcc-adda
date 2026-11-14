"""Passo 4 e 5 da Etapa 3: Random Forest e XGBoost -- mesma interface
(X_treino, y_treino, X_teste) -> Series de score previsto (indexada como
X_teste), pra rodar através do mesmo runner de walk-forward
(modelagem/orquestracao.py). Defaults conservadores (poucas profundidades,
min_samples_leaf/subsample altos) -- dado de painel mensal com ~198 meses não
pede árvore complexa (etapa_3.md: "sem exagerar em complexidade"). Ambos
aceitam `**hiperparametros` pra tuning (modelagem/tuning.py, Etapa 5)."""

from __future__ import annotations

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor


def treinar_random_forest(
    X_treino: pd.DataFrame,
    y_treino: pd.Series,
    seed: int = 42,
    n_estimators: int = 300,
    max_depth: int = 5,
    min_samples_leaf: int = 20,
) -> RandomForestRegressor:
    modelo = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        random_state=seed,
        n_jobs=-1,
    )
    modelo.fit(X_treino, y_treino)
    return modelo


def treinar_xgboost(
    X_treino: pd.DataFrame,
    y_treino: pd.Series,
    seed: int = 42,
    max_depth: int = 3,
    learning_rate: float = 0.05,
    n_estimators: int = 300,
    subsample: float = 0.8,
    colsample_bytree: float = 0.8,
    reg_lambda: float = 1.0,
) -> XGBRegressor:
    modelo = XGBRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        learning_rate=learning_rate,
        subsample=subsample,
        colsample_bytree=colsample_bytree,
        reg_lambda=reg_lambda,
        random_state=seed,
        n_jobs=-1,
    )
    modelo.fit(X_treino, y_treino)
    return modelo


def prever(modelo, X_teste: pd.DataFrame) -> pd.Series:
    return pd.Series(modelo.predict(X_teste), index=X_teste.index)


def prever_random_forest(
    X_treino: pd.DataFrame,
    y_treino: pd.Series,
    X_teste: pd.DataFrame,
    seed: int = 42,
    **hiperparametros,
) -> pd.Series:
    return prever(treinar_random_forest(X_treino, y_treino, seed, **hiperparametros), X_teste)


def prever_xgboost(
    X_treino: pd.DataFrame,
    y_treino: pd.Series,
    X_teste: pd.DataFrame,
    seed: int = 42,
    **hiperparametros,
) -> pd.Series:
    return prever(treinar_xgboost(X_treino, y_treino, seed, **hiperparametros), X_teste)


def importancia_features(modelo) -> pd.Series:
    """Feature importance do RF/XGBoost treinado -- diagnóstico pedido no
    passo 4 do etapa_3.md."""
    return pd.Series(
        modelo.feature_importances_, index=modelo.feature_names_in_
    ).sort_values(ascending=False)
