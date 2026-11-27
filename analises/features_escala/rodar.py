"""Regra de escala do Google Trends no pool de candidatas e variabilidade entre rodadas (2026-11-27).

Dá fonte a dois números do texto que não tinham arquivo:
1. Das 120 candidatas aceitas nas rodadas oficiais (manifest_v3), quantas passam na regra de
   invariância à escala do Trends (`validation.checar_invariancia_escala`), por rota, e quais
   foram excluídas do ranking.
2. A variabilidade entre rodadas com o recorte descrito no texto: para cada feature do Top-10
   que a 1ª rodada teria formado sozinha, a maior |correlação de Pearson| com alguma das dez da
   2ª, nos valores normalizados com dados até dez/2021 e só membros do índice
   (`validation.recorte_redundancia`); a média é o indicador. O `consolidacao_v3.md` traz a
   mesma conta com todas as datas e todas as linhas, que também sai aqui para comparação.

Não gera nem pontua candidata nova: só executa o código já salvo no manifest.
Saída: resultado.md e resultado.csv. Uso (da raiz): uv run python -m analises.features_escala.rodar"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from adda import configuracao
from mega_brain import consolidacao, painel, validation
from relatorio import tabelas, tempos

AQUI = Path(__file__).resolve().parent
MANIFEST = consolidacao.RAIZ / "mega_brain" / "candidates" / "manifest_v3.jsonl"
ROTAS = {"structured": "Structured", "dspy": "DSPy"}


def _similaridade(a: list[pd.Series], b: list[pd.Series]) -> float:
    return float(np.mean([max(abs(x.corr(y)) for y in b) for x in a]))


def rodar() -> pd.DataFrame:
    cfg = configuracao.carregar()
    configuracao.aplicar(cfg)
    panel = painel.construir_painel()
    registros = [r for r in consolidacao.carregar_manifest(MANIFEST) if r["rota"] in ROTAS]
    t = pd.DataFrame([{"id": r["id"], "rota": r["rota"], "rodada": r["rodada"], "usa_trends": "trends_" in r["code"],
                       "invariante_a_escala": consolidacao._invariante(r, panel), "ic_medio": r["ic_medio"], "sharpe": r["sharpe"]}
                      for r in registros])
    t.to_csv(AQUI / "resultado.csv", index=False)
    excluidas = t[~t["invariante_a_escala"]]
    assert excluidas["usa_trends"].all(), "candidata sem Trends não pode falhar na regra de escala"

    oficial = consolidacao.montar_configuracoes()
    md = ["# Regra de escala do Trends e variabilidade entre rodadas (v6)", "",
          "Gerado por `analises/features_escala/rodar.py` a partir de `mega_brain/candidates/manifest_v3.jsonl`. "
          "Candidata a candidata em `resultado.csv`.", "", "## Candidatas que passam na regra de escala", "",
          "| Rota | Aceitas | Passam na regra | Excluídas do ranking |", "|---|---|---|---|"]
    for rota, nome in ROTAS.items():
        da_rota = t[t["rota"] == rota]
        md.append(f"| {nome} | {len(da_rota)} | {int(da_rota['invariante_a_escala'].sum())} | {int((~da_rota['invariante_a_escala']).sum())} |")
    md += [f"| Total | {len(t)} | {int(t['invariante_a_escala'].sum())} | {len(excluidas)} |", "",
           f"As {len(excluidas)} excluídas usam o Trends no código (todas). Ids: "
           + "; ".join(f"{ROTAS[rota]} {sorted(excluidas[excluidas['rota'] == rota]['id'].tolist())}" for rota in ROTAS) + ".", "",
           "## Variabilidade entre rodadas", "",
           "| Rota | Top-10 da 1ª rodada (ids) | Top-10 da 2ª rodada (ids) | Similaridade (até 2021, só membros) | Similaridade (todas as datas e linhas) |",
           "|---|---|---|---|---|"]
    for rota, nome in ROTAS.items():
        tops = {rodada: consolidacao.selecionar_top_n([r for r in registros if r["rodada"] == rodada], rota, panel) for rodada in (1, 2)}
        cheias = {rodada: consolidacao._normalizadas(top, panel) for rodada, top in tops.items()}
        recortadas = {rodada: [validation.recorte_redundancia(s, panel) for s in series] for rodada, series in cheias.items()}
        final = consolidacao.selecionar_top_n(registros, rota, panel)
        assert [r["id"] for r in final] == [r["id"] for r in oficial[rota]], f"Top-10 refeito de {rota} difere do oficial"
        md.append(f"| {nome} | {[r['id'] for r in tops[1]]} | {[r['id'] for r in tops[2]]} | "
                  f"{tabelas.num(_similaridade(recortadas[1], recortadas[2]), 4, sinal=False)} | "
                  f"{tabelas.num(_similaridade(cheias[1], cheias[2]), 4, sinal=False)} |")
    md += ["", "Similaridade = média, sobre as dez features da 1ª rodada, da maior |correlação de Pearson| com alguma das dez da 2ª. "
           "A primeira coluna é o recorte do texto; a segunda é a de `mega_brain/candidates/consolidacao_v3.md`. "
           "O Top-10 final refeito aqui (as duas rodadas juntas) é igual ao oficial nas duas rotas.", ""]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return t


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tempos.ARQUIVO = Path(tmp) / "tempos.jsonl"  # análise não entra no registro de tempos
        rodar()
    print((AQUI / "resultado.md").read_text())
