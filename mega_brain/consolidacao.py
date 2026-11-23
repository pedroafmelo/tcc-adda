"""Consolida o pool de candidatas (manifest_v3.jsonl, 2 rodadas por rota) nas
4 configurações (Baseline/Structured/DSPy/Combined) e congela a escolha em
`modelagem/resultados/configuracao_final.json`.

Regra (registrada antes de rodar): por rota, ranquear o pool UNIDO das
rodadas por `ic_medio + sharpe` da janela de descoberta (2019–2021, só
membros do índice) e percorrer o ranking pulando a candidata redundante
(correlação > 0,95 com alguma já escolhida, medida até 2021 nos membros) e a
que depende da escala do SVI (regra de 2026-11-21). Para em 10. Baseline entra inteiro (5
features manuais); Combined = Top-10 Structured + Top-10 DSPy."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from mega_brain import contract, validation

logger = logging.getLogger(__name__)

TOP_N_POR_ROTA = 10
RAIZ = Path(__file__).resolve().parent.parent
CONFIGURACAO_FINAL = RAIZ / "modelagem" / "resultados" / "configuracao_final.json"


def carregar_manifest(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8") as arquivo:
        return [json.loads(linha) for linha in arquivo if linha.strip()]


def _score(registro: dict) -> float:
    return registro["ic_medio"] + registro["sharpe"]


def selecionar_top_n(
    registros: list[dict], rota: str, panel: pd.DataFrame, n: int = TOP_N_POR_ROTA, limiar: float = 0.95
) -> list[dict]:
    """Top-n da rota pela regra gulosa (ver docstring do módulo). Se menos de
    n sobreviverem ao filtro, devolve as que houver e avisa no log."""
    da_rota = [r for r in registros if r["rota"] == rota and r["ic_medio"] is not None and r["sharpe"] is not None]
    elegivel = contract.elegibilidade(panel)
    escolhidas: list[dict] = []
    normalizadas: list[pd.Series] = []
    for registro in sorted(da_rota, key=_score, reverse=True):
        if len(escolhidas) == n:
            break
        try:  # regra de 2026-11-21: só features invariantes à escala do SVI
            validation.checar_invariancia_escala(registro["code"], panel)
        except ValueError:
            continue
        normalizada = contract.normalizar_cross_sectional(validation.executar_candidata(registro["code"], panel), elegivel)
        normalizada = validation.recorte_redundancia(normalizada, panel)
        try:
            validation.checar_redundancia(normalizada, normalizadas, limiar)
        except ValueError:
            continue
        escolhidas.append(registro)
        normalizadas.append(normalizada)
    if len(escolhidas) < n:
        logger.warning("Rota %s: só %d de %d candidatas sobreviveram ao filtro de redundância.", rota, len(escolhidas), n)
    return escolhidas


def _normalizadas(registros: list[dict], panel: pd.DataFrame) -> list[pd.Series]:
    elegivel = contract.elegibilidade(panel)
    return [
        contract.normalizar_cross_sectional(validation.executar_candidata(r["code"], panel), elegivel)
        for r in registros
    ]


def quadro_variacao(registros: list[dict], rota: str, panel: pd.DataFrame, n: int = TOP_N_POR_ROTA) -> dict:
    """Quanto o Top-n depende da aleatoriedade da LLM: de qual rodada vieram as
    features do Top-n final, o Top-n que cada rodada teria sozinha (ids e
    médias de IC/Sharpe de descoberta) e a similaridade entre os Top-n das
    rodadas (média, sobre as features da 1ª, da maior |correlação| com alguma
    feature da 2ª). Candidatas diferentes têm ids diferentes, então
    "features em comum" é medido por correlação, não por id."""
    final = selecionar_top_n(registros, rota, panel, n)
    por_rodada = {}
    for rodada in sorted({r["rodada"] for r in registros if r["rota"] == rota}):
        top = selecionar_top_n([r for r in registros if r.get("rodada") == rodada], rota, panel, n)
        por_rodada[rodada] = {
            "ids": [r["id"] for r in top],
            "ic_medio": sum(r["ic_medio"] for r in top) / len(top) if top else None,
            "sharpe": sum(r["sharpe"] for r in top) / len(top) if top else None,
            "registros": top,
        }
    similaridade = None
    rodadas = list(por_rodada)
    if len(rodadas) >= 2 and por_rodada[rodadas[0]]["registros"] and por_rodada[rodadas[1]]["registros"]:
        a = _normalizadas(por_rodada[rodadas[0]]["registros"], panel)
        b = _normalizadas(por_rodada[rodadas[1]]["registros"], panel)
        similaridade = sum(max(abs(x.corr(y)) for y in b) for x in a) / len(a)
    for info in por_rodada.values():
        info.pop("registros")
    contagem: dict[int, int] = {}
    for r in final:
        contagem[r["rodada"]] = contagem.get(r["rodada"], 0) + 1
    return {"final_por_rodada": contagem, "rodadas": por_rodada, "similaridade_media": similaridade}


def _invariante(registro: dict, panel: pd.DataFrame) -> bool:
    try:
        validation.checar_invariancia_escala(registro["code"], panel)
    except ValueError:
        return False
    return True


def gerar_configuracao(manifest: Path, panel: pd.DataFrame, destino: Path = CONFIGURACAO_FINAL) -> dict:
    """Escolhe as features das 4 configurações e grava em `destino` (mantém a
    seção `modelos`, se já existir)."""
    registros = carregar_manifest(manifest)
    structured = [r["id"] for r in selecionar_top_n(registros, "structured", panel)]
    dspy = [r["id"] for r in selecionar_top_n(registros, "dspy", panel)]
    configuracao = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {}
    manifest = Path(manifest).resolve()
    configuracao["manifest"] = str(manifest.relative_to(RAIZ)) if manifest.is_relative_to(RAIZ) else str(manifest)
    configuracao["features"] = {
        "baseline": [r["id"] for r in registros if r["rota"] == "baseline" and _invariante(r, panel)],
        "structured": structured,
        "dspy": dspy,
        "combined": structured + dspy,
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(configuracao, ensure_ascii=False, indent=2), encoding="utf-8")
    return configuracao


def montar_configuracoes(caminho: Path = CONFIGURACAO_FINAL) -> dict[str, list[dict]]:
    """Devolve as 4 configurações congeladas: cada uma é a lista de registros
    do manifest (id, code, justificativa, rota, ic_medio, sharpe) na ordem
    gravada em `configuracao_final.json`."""
    configuracao = json.loads(Path(caminho).read_text(encoding="utf-8"))
    manifest = RAIZ / configuracao["manifest"]  # caminho absoluto continua absoluto
    por_id = {r["id"]: r for r in carregar_manifest(manifest)}
    return {nome: [por_id[i] for i in ids] for nome, ids in configuracao["features"].items()}


def _escrever_relatorio(configuracao: dict, quadros: dict, registros: list[dict], destino: Path) -> None:
    por_id = {r["id"]: r for r in registros}
    linhas = [
        "# Consolidação v3 — Top-10 por rota (pool unido das 2 rodadas)",
        "",
        "Gerado por `python -m mega_brain.consolidacao`. Pontuação só na janela de descoberta",
        "(2019–2021), só membros do índice, alvo = excesso sobre o Ibovespa. Nenhum número de 2022+.",
        "",
    ]
    for rota in ("structured", "dspy"):
        linhas += [f"## {rota.capitalize()}", "", "| id | rodada | IC médio | Sharpe | justificativa |", "|---|---|---|---|---|"]
        for i in configuracao["features"][rota]:
            r = por_id[i]
            linhas.append(f"| {i} | {r['rodada']} | {r['ic_medio']:+.4f} | {r['sharpe']:+.3f} | {r['justificativa'][:90]} |")
        q = quadros[rota]
        linhas += ["", f"Origem do Top-10 final por rodada: {q['final_por_rodada']}."]
        for rodada, info in q["rodadas"].items():
            linhas.append(
                f"Top-10 que a rodada {rodada} teria sozinha: IC médio {info['ic_medio']:+.4f}, Sharpe médio {info['sharpe']:+.3f}."
            )
        sim = q["similaridade_media"]
        linhas += [f"Similaridade entre os Top-10 das rodadas (média da maior |correlação|): {sim:.2f}." if sim is not None else "", ""]
    destino.write_text("\n".join(linhas), encoding="utf-8")


if __name__ == "__main__":
    from mega_brain import painel, regeracao

    painel_df = painel.construir_painel()
    configuracao = gerar_configuracao(regeracao.MANIFEST_V3, painel_df)
    registros = carregar_manifest(regeracao.MANIFEST_V3)
    quadros = {rota: quadro_variacao(registros, rota, painel_df) for rota in ("structured", "dspy")}
    _escrever_relatorio(configuracao, quadros, registros, regeracao.MANIFEST_V3.parent / "consolidacao_v3.md")
    print(json.dumps(configuracao["features"], indent=2))
