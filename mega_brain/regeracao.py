"""Regeração das features da LLM com a esteira corrigida (universo
ponto-no-tempo, alvo único) -- 2 rodadas independentes por rota.

Protocolo de cada rodada (o mesmo vale para a ablação "sem Trends"):
Structured Prompting gera até a meta de aceitas; o MIPRO é recompilado com as
justificativas Structured DAQUELA rodada (cenários de teste das instruções); a
DSPy gera até a meta. Tudo vai para `manifest_v3.jsonl` com o campo `rodada`;
manifests v1/v2 e o programa compilado antigo não são tocados. Cada chamada à
LLM grava tokens (e custo, quando o litellm informa) em `custos_v3.jsonl`."""

from __future__ import annotations

import json
from pathlib import Path

import anthropic
import pandas as pd

from mega_brain import dspy_pipeline, runner, structured_prompting
from relatorio.tempos import cronometro

MANIFEST_V3 = runner.CANDIDATES_DIR / "manifest_v3.jsonl"
CUSTOS_V3 = runner.CANDIDATES_DIR / "custos_v3.jsonl"
MULTIPLICADOR_TENTATIVAS = 3  # teto de gerações por rota = 3 x meta de aceitas


def _pasta_programa(rodada: int) -> Path:
    return runner.CANDIDATES_DIR / f"dspy_programa_v3_r{rodada}"


def _registrar_custo(rota: str, rodada: int, fase: str, modelo: str, entrada: int, saida: int, custo_usd=None) -> None:
    linha = {
        "rota": rota, "rodada": rodada, "fase": fase, "modelo": modelo,
        "input_tokens": entrada, "output_tokens": saida, "custo_usd": custo_usd,
    }
    with CUSTOS_V3.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")


def _registrar_historico_dspy(lm, desde: int, rodada: int, fase: str) -> None:
    """Chamadas feitas pelo DSPy desde o índice `desde` do histórico do LM."""
    for chamada in lm.history[desde:]:
        uso = chamada.get("usage") or {}
        _registrar_custo(
            "dspy", rodada, fase, chamada.get("model") or getattr(lm, "model", ""),
            uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0), chamada.get("cost"),
        )


def rodar_rodada(
    rodada: int,
    panel: pd.DataFrame,
    alvo: pd.Series,
    n_aceitas: int = 30,
    manifest: Path = MANIFEST_V3,
    client=None,
) -> dict:
    """Roda uma rodada completa (Structured -> MIPRO -> DSPy). Retomável: o
    que já está no manifest para esta rodada conta na meta, e um programa
    compilado já salvo para a rodada é reaproveitado."""
    client = client or anthropic.Anthropic()
    teto = MULTIPLICADOR_TENTATIVAS * n_aceitas

    def gerar_structured(justificativas: list[str]) -> tuple[str, str]:
        return structured_prompting.gerar_candidata(
            client, justificativas,
            ao_usar=lambda uso: _registrar_custo(
                "structured", rodada, "geracao", structured_prompting.MODELO, uso.input_tokens, uso.output_tokens
            ),
        )

    with cronometro("llm_geracao", rota="structured", rodada=rodada, n_aceitas=n_aceitas):
        runner._rodar_lote_generico(n_aceitas, gerar_structured, "structured", panel, alvo, rodada, manifest, teto)
    justificativas_structured = [
        r["justificativa"] for r in runner._ler_manifest(manifest)
        if r["rota"] == "structured" and r.get("rodada") == rodada
    ]

    lm = dspy_pipeline.configurar_lm()
    pasta = _pasta_programa(rodada)
    if pasta.exists():
        programa = dspy_pipeline.carregar_programa(pasta)
    else:
        inicio = len(lm.history)
        try:  # registra o que já foi cobrado mesmo se a compilação cair (ex.: sem crédito)
            with cronometro("llm_mipro", rota="dspy", rodada=rodada):
                programa = dspy_pipeline.otimizar_programa(panel, alvo, justificativas_structured)
        finally:
            _registrar_historico_dspy(lm, inicio, rodada, "mipro")
        dspy_pipeline.salvar_programa(programa, pasta)

    inicio = len(lm.history)
    try:
        with cronometro("llm_geracao", rota="dspy", rodada=rodada, n_aceitas=n_aceitas):
            runner._rodar_lote_generico(
                n_aceitas, lambda j: dspy_pipeline.gerar_candidata_dspy(programa, j), "dspy", panel, alvo, rodada, manifest, teto
            )
    finally:
        _registrar_historico_dspy(lm, inicio, rodada, "geracao")

    linhas = [r for r in runner._ler_manifest(manifest) if r.get("rodada") == rodada]
    return {rota: sum(r["rota"] == rota for r in linhas) for rota in ("structured", "dspy")}


def repontuar_baseline(panel: pd.DataFrame, alvo: pd.Series, manifest: Path = MANIFEST_V3) -> list[dict]:
    """As 5 features manuais (não vêm de LLM, não são regeradas) repontuadas
    com o alvo e o universo corrigidos, no manifest novo com `rodada = 0`."""
    fila = iter(runner.BASELINE_FEATURES)

    def gerar_fn(justificativas: list[str]) -> tuple[str, str]:
        func, justificativa = next(fila)
        return runner._codigo_como_compute_feature(func), justificativa

    n = len(runner.BASELINE_FEATURES)
    return runner._rodar_lote_generico(n, gerar_fn, "baseline", panel, alvo, 0, manifest, n)


if __name__ == "__main__":
    import sys

    from mega_brain import painel

    painel_df = painel.construir_painel()
    print(rodar_rodada(int(sys.argv[1]), painel_df, runner.calcular_alvo(painel_df)))
