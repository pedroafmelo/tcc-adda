"""Seleção do modelo de cada configuração -- só com dados <= 2021.

Regra (registrada antes de rodar): para cada configuração, os 4 modelos (RF,
XGBoost, LSTM, GRU) são tunados em `tuning.JANELA_TUNING` (walk-forward anual
2016–2021, alvo único, só membros do índice). A nota de cada modelo é
`ic_medio + sharpe` do melhor ponto da grade; vence a maior nota, e diferença
< 0,01 conta como empate, resolvido a favor do mais simples
(RF < XGBoost < GRU < LSTM). "Fábrica vs tunado" não existe: os valores de
fábrica estão nas grades. O resultado vai para `configuracao_final.json`.

v6 (spec docs/superpowers/specs/2026-11-22-v6-metodo-redes-design.md), com o
bloco `protocolo` no JSON: (a) a grade de cada família é pontuada com a média
das previsões de 3 sementes; (b) o melhor ponto de cada família é repontuado
com o ensemble de 10 sementes -- a família vencedora e o IC que calibra as
views (vencedor e melhor árvore) saem dessa nota. Sem `protocolo` = v5."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import pandas as pd

from mega_brain import consolidacao, runner
from modelagem import avaliacao, dados, orquestracao, particao, recorrentes, tuning
from relatorio.tempos import cronometro

ORDEM_SIMPLICIDADE = ["random_forest", "xgboost", "gru", "lstm"]
TOLERANCIA_EMPATE = 0.01


def escolher_vencedor(notas: dict[str, float]) -> str:
    melhor = max(notas.values())
    if melhor == float("-inf"):  # nenhum ponto da grade pontuou: fica o mais simples
        return next(m for m in ORDEM_SIMPLICIDADE if m in notas)
    return next(m for m in ORDEM_SIMPLICIDADE if m in notas and melhor - notas[m] < TOLERANCIA_EMPATE)


PROTOCOLO_V6 = {
    "alvo_treino": "z_mes",
    "sementes_selecao": [0, 1, 2],
    "sementes_previsao": list(range(10)),
    "early_stopping": {"epocas_max": 100, "paciencia": 5, "meses_validacao": 24},
    "retreino_early_stopping": "mesmos passos do otimizador que E* épocas no treino interno (Goodfellow et al. 2016, Alg. 7.2)",
}
EPOCAS_V6 = consolidacao.CONFIGURACAO_FINAL.parent / "epocas_early_stopping_v6.jsonl"


def _gravar_epocas(destino: Path, **contexto) -> None:
    """Grava (e esvazia) os E* acumulados em recorrentes.EPOCAS_ESCOLHIDAS."""
    with destino.open("a", encoding="utf-8") as arquivo:
        for registro in recorrentes.EPOCAS_ESCOLHIDAS:
            arquivo.write(json.dumps({**contexto, **registro}, ensure_ascii=False) + "\n")
    recorrentes.EPOCAS_ESCOLHIDAS.clear()


def avaliar_validacao(
    modelo: str, params: dict, X: pd.DataFrame, alvo: pd.Series, panel: pd.DataFrame, protocolo: dict | None = None,
) -> tuple[float, float]:
    """(nota, IC médio) do modelo nas previsões walk-forward de JANELA_TUNING
    (<= 2021) com as sementes de previsão (v6: ensemble de 10; v5: uma rodada).
    O IC calibra as views do Black-Litterman (Grinold & Kahn)."""
    janelas = particao.gerar_janelas_walk_forward(X.index.get_level_values("data"), *tuning.JANELA_TUNING, treino_minimo_anos=2)
    previsoes = orquestracao.prever_walk_forward(modelo, params, X, alvo, janelas, protocolo)
    return tuning._score(previsoes, alvo, panel, True), float(avaliacao.avaliar_previsoes(previsoes, alvo).ic_medio)


def rodar(panel: pd.DataFrame, caminho: Path = consolidacao.CONFIGURACAO_FINAL, protocolo: dict | None = None) -> dict:
    """Tuna os 4 modelos por configuração e grava a escolha. Retomável: a
    configuração já presente em `modelos` é pulada (o arquivo é gravado depois
    de cada uma). `protocolo` (v6) é gravado no JSON; trocar de protocolo com
    `modelos` já preenchido é erro (misturaria v5 e v6)."""
    alvo = runner.calcular_alvo(panel)
    configs = consolidacao.montar_configuracoes(caminho)
    configuracao = json.loads(caminho.read_text(encoding="utf-8"))
    modelos = configuracao.setdefault("modelos", {})
    if modelos and configuracao.get("protocolo") != protocolo:
        raise ValueError("`modelos` já tem escolhas de outro protocolo: faça o backup e zere `modelos` antes")
    if protocolo is not None:
        configuracao["protocolo"] = protocolo

    for nome, registros in configs.items():
        if nome in modelos:
            continue
        X = dados.montar_matriz_features(registros, panel)
        tunar = {
            "random_forest": tuning.tunar_random_forest,
            "xgboost": tuning.tunar_xgboost,
            "lstm": partial(tuning.tunar_recorrente, tipo="lstm"),
            "gru": partial(tuning.tunar_recorrente, tipo="gru"),
        }
        grade = {}
        for modelo, fn in tunar.items():
            with cronometro("tuning", config=nome, modelo=modelo):
                grade[modelo] = fn(X, alvo, panel, protocolo=protocolo)
            _gravar_epocas(EPOCAS_V6, config=nome, modelo=modelo, etapa="grade")
        # etapa (b): melhor ponto de cada família com as sementes de previsão (v5: a mesma rodada da grade)
        with cronometro("repontuacao", config=nome):
            final = {}
            for m, (params, _) in grade.items():
                final[m] = avaliar_validacao(m, params, X, alvo, panel, protocolo)
                _gravar_epocas(EPOCAS_V6, config=nome, modelo=m, etapa="repontuacao")
        notas = {m: nota for m, (nota, _) in final.items()}
        vencedor = escolher_vencedor(notas)
        # robustez: a melhor árvore pela mesma regra, só entre RF e XGBoost
        arvore = escolher_vencedor({m: notas[m] for m in ("random_forest", "xgboost")})
        modelos[nome] = {
            "modelo": vencedor,
            "params": grade[vencedor][0],
            "nota_validacao": notas[vencedor],
            "ic_validacao": final[vencedor][1],
            "melhor_arvore": {
                "modelo": arvore,
                "params": grade[arvore][0],
                "nota_validacao": notas[arvore],
                "ic_validacao": final[arvore][1],
            },
            "notas_todos": notas,
            "notas_grade": {m: nota for m, (_, nota) in grade.items()},
            "params_todos": {m: params for m, (params, _) in grade.items()},
        }
        caminho.write_text(json.dumps(configuracao, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{nome}] vencedor: {vencedor} (nota {notas[vencedor]:+.3f}); notas: {notas}")

    return modelos


if __name__ == "__main__":
    from mega_brain import painel

    rodar(painel.construir_painel(), protocolo=PROTOCOLO_V6)
