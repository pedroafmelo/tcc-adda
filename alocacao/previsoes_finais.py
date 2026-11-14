"""Passo 8 da Etapa 5: gera as previsões (views) dos 4 representantes finais
de retorno -- hiperparâmetros já fechados em
`modelagem/resultados/comparacao_final.md` ("Decisão final: 4 representantes
fechados pro Black-Litterman"). Reaproveita a mesma infraestrutura de
walk-forward da Etapa 3 (modelagem/orquestracao.py), sem re-treinar nada com
critério novo -- só empacota a escolha já feita."""

from __future__ import annotations

from functools import partial

import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import arvores, dados, orquestracao, particao, recorrentes


LOOKBACK = 12

MODELOS_FINAIS = {
    "baseline": partial(arvores.prever_random_forest, n_estimators=300, max_depth=5, min_samples_leaf=20),
    "structured": partial(arvores.prever_random_forest, n_estimators=300, max_depth=5, min_samples_leaf=20),
    "combined": partial(arvores.prever_xgboost, max_depth=3, learning_rate=0.05, n_estimators=200),
}
# dspy usa o caminho sequencial (LSTM), tratado separado em gerar_previsoes


def gerar_previsoes(panel_df: pd.DataFrame) -> dict[str, pd.Series]:
    """Devolve {config: previsoes}, uma Series (ativo, data) -> score por
    config, cobrindo a janela de avaliação (2022-2024)."""
    retorno_futuro = runner.calcular_retorno_futuro(panel_df)
    configs = consolidacao.montar_configuracoes()
    datas = panel_df.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO)

    previsoes = {}
    for nome, modelo_fn in MODELOS_FINAIS.items():
        X = dados.montar_matriz_features(configs[nome], panel_df)
        previsoes[nome] = orquestracao.rodar_walk_forward(modelo_fn, X, retorno_futuro, janelas)

    X_dspy = dados.montar_matriz_features(configs["dspy"], panel_df)
    previsoes["dspy"] = orquestracao.rodar_walk_forward_sequencial(
        partial(recorrentes.prever_lstm, taxa_aprendizado=0.003),
        X_dspy, retorno_futuro, janelas, lookback=LOOKBACK,
    )

    return previsoes
