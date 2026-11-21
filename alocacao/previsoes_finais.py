"""Gera as previsões (views do Black-Litterman) das 4 configurações a partir
da configuração congelada em `modelagem/resultados/configuracao_final.json`,
com a mesma infraestrutura de walk-forward da Etapa 3."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import arvores, dados, orquestracao, particao, recorrentes


LOOKBACK = 12
CONFIGURACAO_FINAL = Path(__file__).resolve().parent.parent / "modelagem" / "resultados" / "configuracao_final.json"

TABULARES = {"random_forest": arvores.prever_random_forest, "xgboost": arvores.prever_xgboost}
RECORRENTES = {"lstm": recorrentes.prever_lstm, "gru": recorrentes.prever_gru}


def gerar_previsoes(
    panel_df: pd.DataFrame,
    caminho: Path = CONFIGURACAO_FINAL,
    usar_arvore: bool = False,
    apenas: list[str] | None = None,
) -> dict[str, pd.Series]:
    """Devolve {config: previsoes}, uma Series (ativo, data) -> score por
    config, cobrindo a janela de avaliação. Features (Top-10) e modelo/
    hiperparâmetros de cada config vêm de `configuracao_final.json`, escolhidos
    só com dados <= 2021 (modelagem/selecao.py) -- nada é decidido aqui.
    `usar_arvore=True` usa a melhor árvore de cada configuração (robustez);
    `apenas` restringe às configurações listadas (ablações)."""
    escolha = json.loads(caminho.read_text(encoding="utf-8"))["modelos"]
    if apenas is not None:
        escolha = {nome: escolha[nome] for nome in apenas}
    if usar_arvore:
        escolha = {nome: modelo["melhor_arvore"] for nome, modelo in escolha.items()}
    alvo = runner.calcular_alvo(panel_df)
    configs = consolidacao.montar_configuracoes(caminho)
    datas = panel_df.index.get_level_values("data")
    janelas = particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO)

    previsoes = {}
    for nome, modelo in escolha.items():
        X = dados.montar_matriz_features(configs[nome], panel_df)
        if modelo["modelo"] in RECORRENTES:
            fn = partial(RECORRENTES[modelo["modelo"]], **modelo["params"])
            previsoes[nome] = orquestracao.rodar_walk_forward_sequencial(fn, X, alvo, janelas, lookback=LOOKBACK)
        else:
            fn = partial(TABULARES[modelo["modelo"]], **modelo["params"])
            previsoes[nome] = orquestracao.rodar_walk_forward(fn, X, alvo, janelas)
    return previsoes
