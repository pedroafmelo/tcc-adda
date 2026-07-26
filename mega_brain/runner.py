"""Runner da rota Structured Prompting: gera candidatas, valida contra o
painel real, pontua (IC de Spearman + Sharpe) e salva as que passarem em
`mega_brain/candidates/manifest.jsonl`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import anthropic
import dspy
import pandas as pd

from mega_brain import contract, dspy_pipeline, scoring, structured_prompting, validation
from mega_brain.painel import JANELA_DESCOBERTA, filtrar_janela

CANDIDATES_DIR = Path(__file__).resolve().parent / "candidates"
MANIFEST = CANDIDATES_DIR / "manifest.jsonl"


def calcular_retorno_futuro(panel: pd.DataFrame) -> pd.Series:
    """Retorno excedente: retorno do ativo no mês seguinte menos a média
    cross-sectional simples do universo naquele mês.

    Simplificação conhecida: usamos a média do próprio universo como proxy
    do Ibovespa, já que não extraímos o índice separadamente (ver
    knowledge_base/schema.md). Trocar por um benchmark real é só substituir
    esta função depois -- o resto do runner não muda.
    """
    preco = panel["preco"]
    retorno = preco.groupby(level="ativo").transform(lambda s: s.shift(-1) / s - 1)
    benchmark = retorno.groupby(level="data").transform("mean")
    return retorno - benchmark


def _proximo_id() -> int:
    """Conta quantas linhas já existem no manifesto, pra continuar a
    numeração em vez de reiniciar do zero a cada chamada de rodar_lote
    (senão duas rodadas geram `id` duplicado)."""
    if not MANIFEST.exists():
        return 0
    with MANIFEST.open(encoding="utf-8") as arquivo:
        return sum(1 for _ in arquivo)


def _rodar_lote_generico(
    n_candidatas: int,
    gerar_fn: Callable[[list[str]], tuple[str, str]],
    rota: str,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
) -> list[dict]:
    """Laço comum às duas rotas: gera, valida, pontua só na janela de
    descoberta, salva em `candidates/manifest.jsonl`. `gerar_fn` isola a
    única diferença real entre Structured Prompting e DSPy -- como uma
    candidata é gerada. Candidatas que falham na validação são só logadas
    (não salvas); as que passam são pontuadas e gravadas, uma linha por
    candidata."""
    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)

    proximo_id = _proximo_id()
    aceitas_normalizadas: list[pd.Series] = []
    justificativas_aceitas: list[str] = []
    salvas: list[dict] = []

    for i in range(n_candidatas):
        code, justificativa = gerar_fn(justificativas_aceitas)

        try:
            normalizado = validation.validar_candidata(code, panel, aceitas_normalizadas)
        except ValueError as erro:
            print(f"[{i + 1}/{n_candidatas}] rejeitada na validação: {erro}")
            continue

        # Pontuar só com a janela de descoberta (jan/2019-dez/2021) -- é a
        # única onde a decisão de aceitar/rejeitar pode se basear, senão
        # "vaza" informação da janela de avaliação pra decisão de design.
        # O painel usado pra CALCULAR a feature (validar_candidata acima)
        # continua completo -- só o score é recortado.
        normalizado_descoberta = filtrar_janela(normalizado, *JANELA_DESCOBERTA)
        retorno_descoberta = filtrar_janela(retorno_futuro, *JANELA_DESCOBERTA)
        score = scoring.pontuar_candidata(normalizado_descoberta, retorno_descoberta)
        metadata = contract.CandidateMetadata(code=code, justificativa=justificativa, rota=rota)

        registro = {
            "id": proximo_id + len(salvas),
            "rota": metadata.rota,
            "code": metadata.code,
            "justificativa": metadata.justificativa,
            "ic_medio": float(score.ic_medio) if pd.notna(score.ic_medio) else None,
            "sharpe": float(score.sharpe) if pd.notna(score.sharpe) else None,
        }
        with MANIFEST.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")

        aceitas_normalizadas.append(normalizado)
        justificativas_aceitas.append(justificativa)
        salvas.append(registro)
        print(
            f"[{i + 1}/{n_candidatas}] aceita: IC={registro['ic_medio']} Sharpe={registro['sharpe']}"
        )

    return salvas


def rodar_lote(
    n_candidatas: int,
    client: anthropic.Anthropic,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
) -> list[dict]:
    """Gera `n_candidatas` via Structured Prompting."""

    def gerar_fn(justificativas_aceitas: list[str]) -> tuple[str, str]:
        return structured_prompting.gerar_candidata(client, justificativas_aceitas)

    return _rodar_lote_generico(n_candidatas, gerar_fn, "structured", panel, retorno_futuro)


def rodar_lote_dspy(
    n_candidatas: int,
    programa: dspy.Module,
    panel: pd.DataFrame,
    retorno_futuro: pd.Series,
) -> list[dict]:
    """Gera `n_candidatas` via DSPy/MIPRO. `programa` já deve estar
    compilado (dspy_pipeline.otimizar_programa) e o LM global do DSPy já
    configurado (dspy_pipeline.configurar_lm)."""

    def gerar_fn(justificativas_aceitas: list[str]) -> tuple[str, str]:
        return dspy_pipeline.gerar_candidata_dspy(programa, justificativas_aceitas)

    return _rodar_lote_generico(n_candidatas, gerar_fn, "dspy", panel, retorno_futuro)
