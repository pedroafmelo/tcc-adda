"""Seleção do modelo de cada configuração -- só com dados <= 2021.

Regra (registrada antes de rodar): para cada configuração, os 4 modelos (RF,
XGBoost, LSTM, GRU) são tunados em `tuning.JANELA_TUNING` (walk-forward anual
2016–2021, alvo único, só membros do índice). A nota de cada modelo é
`ic_medio + sharpe` do melhor ponto da grade; vence a maior nota, e diferença
< 0,01 conta como empate, resolvido a favor do mais simples
(RF < XGBoost < GRU < LSTM). "Fábrica vs tunado" não existe: os valores de
fábrica estão nas grades. O resultado vai para `configuracao_final.json`."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import pandas as pd

from mega_brain import consolidacao, runner
from modelagem import arvores, avaliacao, dados, orquestracao, particao, recorrentes, tuning

ORDEM_SIMPLICIDADE = ["random_forest", "xgboost", "gru", "lstm"]
TOLERANCIA_EMPATE = 0.01


def escolher_vencedor(notas: dict[str, float]) -> str:
    melhor = max(notas.values())
    return next(m for m in ORDEM_SIMPLICIDADE if m in notas and melhor - notas[m] < TOLERANCIA_EMPATE)


PREVER = {
    "random_forest": arvores.prever_random_forest,
    "xgboost": arvores.prever_xgboost,
    "lstm": recorrentes.prever_lstm,
    "gru": recorrentes.prever_gru,
}


def ic_validacao(modelo: str, params: dict, X: pd.DataFrame, alvo: pd.Series) -> float:
    """IC médio do modelo nas previsões walk-forward de JANELA_TUNING (<= 2021)
    -- é o IC que calibra as views do Black-Litterman (Grinold & Kahn)."""
    janelas = particao.gerar_janelas_walk_forward(X.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)
    fn = partial(PREVER[modelo], **params)
    if modelo in ("lstm", "gru"):
        previsoes = orquestracao.rodar_walk_forward_sequencial(fn, X, alvo, janelas, lookback=12)
    else:
        previsoes = orquestracao.rodar_walk_forward(fn, X, alvo, janelas)
    return float(avaliacao.avaliar_previsoes(previsoes, alvo).ic_medio)


def rodar(panel: pd.DataFrame, caminho: Path = consolidacao.CONFIGURACAO_FINAL) -> dict:
    """Tuna os 4 modelos por configuração e grava a escolha. Retomável: a
    configuração já presente em `modelos` é pulada (o arquivo é gravado depois
    de cada uma)."""
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(caminho)
    configuracao = json.loads(caminho.read_text(encoding="utf-8"))
    modelos = configuracao.setdefault("modelos", {})

    for nome, registros in configs.items():
        if nome in modelos:
            continue
        X = dados.montar_matriz_features(registros, panel)
        resultados = {
            "random_forest": tuning.tunar_random_forest(X, alvo, panel),
            "xgboost": tuning.tunar_xgboost(X, alvo, panel),
            "lstm": tuning.tunar_recorrente(X, alvo, panel, "lstm"),
            "gru": tuning.tunar_recorrente(X, alvo, panel, "gru"),
        }
        notas = {modelo: nota for modelo, (_, nota) in resultados.items()}
        vencedor = escolher_vencedor(notas)
        # robustez: a melhor árvore pela mesma regra, só entre RF e XGBoost
        arvore = escolher_vencedor({m: notas[m] for m in ("random_forest", "xgboost")})
        modelos[nome] = {
            "modelo": vencedor,
            "params": resultados[vencedor][0],
            "nota_validacao": notas[vencedor],
            "ic_validacao": ic_validacao(vencedor, resultados[vencedor][0], X, alvo),
            "melhor_arvore": {
                "modelo": arvore,
                "params": resultados[arvore][0],
                "nota_validacao": notas[arvore],
                "ic_validacao": ic_validacao(arvore, resultados[arvore][0], X, alvo),
            },
            "notas_todos": notas,
            "params_todos": {modelo: params for modelo, (params, _) in resultados.items()},
        }
        caminho.write_text(json.dumps(configuracao, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{nome}] vencedor: {vencedor} (nota {notas[vencedor]:+.3f}); notas: {notas}")

    return modelos


if __name__ == "__main__":
    from mega_brain import painel

    rodar(painel.construir_painel())
