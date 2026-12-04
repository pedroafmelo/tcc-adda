"""Apêndice dos fatores (c8): correlação mensal de cada fator próprio com o NEFIN.

Duas versões do NEFIN: a cópia local usada na Figura do texto
(`data/raw/others/nefin_factors.csv`, diário até 02/06/2026) e a oficial baixada em
03/12/2026 (`analises/atribuicao_nefin/nefin_factors_2026-12-03.csv`, até 08/09/2026).
Mesma conta de `regime/comparar_fatores_nefin.py` (retornos diários compostos por mês,
último mês parcial descartado), no período todo e na janela de avaliação.
A descrição da construção está em resultado.md (escrita à mão, a partir do código).
Uso (da raiz): uv run python -m analises.fatores_apendice.rodar"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from regime import comparar_fatores_nefin as comp

AQUI = Path(__file__).resolve().parent
VERSOES = {
    "cópia local (a da Figura)": comp.NEFIN_CSV,
    "oficial de 03/12/2026": AQUI.parent / "atribuicao_nefin" / "nefin_factors_2026-12-03.csv",
}
AVALIACAO = ("2022-02-01", "2026-06-01")  # meses de retorno das carteiras da avaliação


def rodar() -> str:
    linhas = ["| NEFIN | Período | Meses | " + " | ".join(comp.FATORES) + " |", "|---|---|---|" + "---|" * len(comp.FATORES)]
    for nome, caminho in VERSOES.items():
        comp.NEFIN_CSV = caminho
        proprio, nefin = comp.carregar_pares()
        assert "BAB" not in pd.read_csv(caminho, nrows=1).columns  # o NEFIN não publica o BAB
        for rotulo, (ini, fim) in (("todo", (None, None)), ("avaliação", AVALIACAO)):
            p, n = proprio.loc[ini:fim], nefin.loc[ini:fim]
            corr = [f"{p[f].corr(n[f]):.2f}".replace(".", ",") for f in comp.FATORES]
            linhas.append(f"| {nome} | {p.index.min():%m/%Y} a {p.index.max():%m/%Y} ({rotulo}) | {len(p)} | " + " | ".join(corr) + " |")
    return "\n".join(linhas)


if __name__ == "__main__":
    print(rodar())
