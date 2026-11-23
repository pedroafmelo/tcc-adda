"""Zeros do Google Trends por coluna e período (2026-11-23).

O Trends vale 0 quando o volume de busca é baixo. Mede a fração de zeros no painel
inteiro e entre os membros do índice no mês, por período (histórico de treino,
descoberta, avaliação). Gera resultado.md.
Uso (da raiz): uv run python -m analises.trends_zeros.rodar"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from mega_brain import contract, painel

AQUI = Path(__file__).resolve().parent
COLUNAS = ["trends_ticker", "trends_empresa", "trends_setor"]
PERIODOS = ([2009, 2018, 2021, 2026], ["2010–18", "2019–21 (descoberta)", "2022–26 (avaliação)"])


def rodar() -> pd.DataFrame:
    p = painel.construir_painel()
    membro = contract.elegibilidade(p).reindex(p.index, fill_value=False)
    periodo = pd.cut(p.index.get_level_values("data").year, PERIODOS[0], labels=PERIODOS[1])
    linhas = []
    for c in COLUNAS:
        zero = p[c] == 0
        por_periodo = zero[membro].groupby(periodo[membro], observed=True).mean()
        linhas.append({"coluna": c, "painel todo": zero.mean(), "membros": zero[membro].mean(), **por_periodo.to_dict()})
    tabela = pd.DataFrame(linhas)
    pct = lambda x: f"{x:.0%}"  # noqa: E731
    md = [
        "# Zeros do Google Trends", "",
        "Gerado por `rodar.py`. Fração de ativos-mês com Trends = 0 (volume de busca baixo).",
        "\"Membros\" = membros do índice no mês, que é o que os modelos usam.", "",
        "| Coluna | Painel todo | Membros | " + " | ".join(PERIODOS[1]) + " |",
        "|---|---|---|" + "---|" * len(PERIODOS[1]),
        *[f"| `{r['coluna']}` | {pct(r['painel todo'])} | {pct(r['membros'])} | "
          + " | ".join(pct(r[k]) for k in PERIODOS[1]) + " |" for r in linhas], "",
    ]
    (AQUI / "resultado.md").write_text("\n".join(md), encoding="utf-8")
    return tabela


if __name__ == "__main__":
    rodar()
    print((AQUI / "resultado.md").read_text())
