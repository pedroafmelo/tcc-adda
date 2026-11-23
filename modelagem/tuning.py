"""Tuning leve de hiperparâmetros -- só em JANELA_TUNING (walk-forward anual
2016–2021), nunca na janela de avaliação, pra não vazar informação da janela
onde os resultados finais são reportados. Grid search pequeno, mesma métrica
de aceitação da Etapa 2 (ic_medio + sharpe sobre as previsões dos folds
concatenadas). LSTM e GRU usam a mesma grade (tunar_recorrente).

v6 (com `protocolo`, ver configuracao_final.json): cada ponto da grade é
treinado com as sementes de `protocolo["sementes_selecao"]` e pontuado pela
média das previsões; alvo z do mês; redes com early stopping (as épocas saem
da grade)."""

from __future__ import annotations

from itertools import product

import pandas as pd

from modelagem import avaliacao, dados, orquestracao, particao

JANELA_TUNING = ("2016-01-01", "2021-12-31")


def _score(previsoes: pd.Series, y: pd.Series, panel: pd.DataFrame, restringir: bool) -> float:
    if restringir:
        previsoes = dados.filtrar_membros_ibov(previsoes, panel)
    resultado = avaliacao.avaliar_previsoes(previsoes, y)
    if pd.isna(resultado.ic_medio) or pd.isna(resultado.sharpe):
        return float("-inf")
    return resultado.ic_medio + resultado.sharpe


GRADE_XGBOOST = {"max_depth": [2, 3, 4], "learning_rate": [0.03, 0.05, 0.1], "n_estimators": [200, 300]}
GRADE_RANDOM_FOREST = {"n_estimators": [200, 300], "max_depth": [3, 5, 7], "min_samples_leaf": [10, 20, 30]}
# épocas = passadas completas pelos dados em mini-lotes (desde a correção do sub-treino)
GRADE_RECORRENTE_V5 = {"hidden_size": [8, 16, 32], "taxa_aprendizado": [1e-3, 3e-3], "epocas": [10, 30, 100], "tamanho_lote": [64, 256]}
# v6: épocas pelo early stopping; sem weight decay (não muda a rede com 3–31 passos/época)
GRADE_RECORRENTE = {"hidden_size": [4, 8, 16], "taxa_aprendizado": [1e-3, 3e-3], "tamanho_lote": [64, 256]}


def _tunar(
    modelo: str, grade: dict, X: pd.DataFrame, y: pd.Series, panel: pd.DataFrame,
    restringir_membros_ibov: bool, protocolo: dict | None,
) -> tuple[dict, float]:
    """Devolve (melhores_hiperparametros, score) -- score é ic_medio+sharpe
    das previsões walk-forward concatenadas de JANELA_TUNING (2016–2021)."""
    datas = X.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *JANELA_TUNING, treino_minimo_anos=2)
    sementes = protocolo["sementes_selecao"] if protocolo else None

    melhor_score, melhor_params = float("-inf"), None
    for valores in product(*grade.values()):
        params = dict(zip(grade.keys(), valores))
        previsoes = orquestracao.prever_walk_forward(modelo, params, X, y, janelas, protocolo, sementes)
        score = _score(previsoes, y, panel, restringir_membros_ibov)
        if melhor_params is None or score > melhor_score:  # grade toda -inf: fica o 1º ponto
            melhor_score, melhor_params = score, params

    return melhor_params, melhor_score


def tunar_xgboost(X, y, panel, restringir_membros_ibov=True, grade=None, protocolo=None) -> tuple[dict, float]:
    return _tunar("xgboost", grade or GRADE_XGBOOST, X, y, panel, restringir_membros_ibov, protocolo)


def tunar_random_forest(X, y, panel, restringir_membros_ibov=True, grade=None, protocolo=None) -> tuple[dict, float]:
    """Etapa 5: representantes de Baseline/Structured -- mesmo protocolo de `tunar_xgboost`."""
    return _tunar("random_forest", grade or GRADE_RANDOM_FOREST, X, y, panel, restringir_membros_ibov, protocolo)


def tunar_recorrente(
    X, y, panel, tipo: str, lookback: int = 12, restringir_membros_ibov=True, grade=None, protocolo=None,
) -> tuple[dict, float]:
    """LSTM e GRU usam a mesma grade. `lookback` fica fixo em 12 (orquestracao.LOOKBACK)."""
    assert lookback == orquestracao.LOOKBACK, "lookback é fixo em 12 meses"
    grade = grade or (GRADE_RECORRENTE if protocolo else GRADE_RECORRENTE_V5)
    return _tunar(tipo, grade, X, y, panel, restringir_membros_ibov, protocolo)
