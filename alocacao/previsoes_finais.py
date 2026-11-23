"""Gera as previsões (views do Black-Litterman) das 4 configurações a partir
da configuração congelada em `modelagem/resultados/configuracao_final.json`,
com a mesma infraestrutura de walk-forward da Etapa 3."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import dados, orquestracao, particao
from relatorio.tempos import cronometro

CONFIGURACAO_FINAL = Path(__file__).resolve().parent.parent / "modelagem" / "resultados" / "configuracao_final.json"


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
    `apenas` restringe às configurações listadas (ablações). O bloco
    `protocolo` do JSON (v6: alvo z, ensemble de 10, early stopping) vale para
    todas; sem ele, v5."""
    configuracao = json.loads(caminho.read_text(encoding="utf-8"))
    escolha, protocolo = configuracao["modelos"], configuracao.get("protocolo")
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
        with cronometro("previsoes_walk_forward", config=nome, modelo=modelo["modelo"], meses=len(janelas)):
            previsoes[nome] = orquestracao.prever_walk_forward(modelo["modelo"], modelo["params"], X, alvo, janelas, protocolo)
    return previsoes
