"""Passo 8 da Etapa 2: consolida o pool de candidatas (manifest.jsonl) nas 4
configurações finais (Baseline/Structured/DSPy/Combined) que seguem pra
Etapa 3.

Critério de seleção (decidido com o usuário em 2026-07-26): Top-10 por rota,
ranqueado por `ic_medio + sharpe` (mesma métrica usada como objetivo do
MIPRO) na janela de descoberta -- os scores já salvos no manifest já são
calculados só nessa janela (ver runner.py). Baseline entra inteiro (só 5
features, sem corte). Combined é a união simples do Top-10 Structured com o
Top-10 DSPy, sem re-ranquear."""

from __future__ import annotations

import json

from mega_brain.runner import MANIFEST

TOP_N_POR_ROTA = 10


def carregar_manifest(caminho=MANIFEST) -> list[dict]:
    registros = []
    with open(caminho, encoding="utf-8") as arquivo:
        for linha in arquivo:
            registros.append(json.loads(linha))
    return registros


def _score(registro: dict) -> float:
    return registro["ic_medio"] + registro["sharpe"]


def _top_n_da_rota(registros: list[dict], rota: str, n: int) -> list[dict]:
    da_rota = [
        r for r in registros
        if r["rota"] == rota and r["ic_medio"] is not None and r["sharpe"] is not None
    ]
    return sorted(da_rota, key=_score, reverse=True)[:n]


def montar_configuracoes(caminho=MANIFEST) -> dict[str, list[dict]]:
    """Devolve as 4 configurações: cada uma é uma lista de registros do
    manifest (id, code, justificativa, rota, ic_medio, sharpe)."""
    registros = carregar_manifest(caminho)

    baseline = [r for r in registros if r["rota"] == "baseline"]
    structured = _top_n_da_rota(registros, "structured", TOP_N_POR_ROTA)
    dspy = _top_n_da_rota(registros, "dspy", TOP_N_POR_ROTA)
    combined = structured + dspy

    return {
        "baseline": baseline,
        "structured": structured,
        "dspy": dspy,
        "combined": combined,
    }
