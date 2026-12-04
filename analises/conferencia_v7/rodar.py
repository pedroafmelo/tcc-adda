"""Conferência de números do texto contra os resultados da v7 (2026-12-03).

Lê os arquivos gerados pelas análises (nada é recalculado aqui, exceto onde indicado) e
confere cada número citado. O tempo do ciclo de decisão está em analises/tempos_v7 e o t de
MQO do alfa ativo em analises/atribuicao_nefin. Uso (da raiz):
uv run python -m analises.conferencia_v7.rodar"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
A = AQUI.parent
RAIZ = A.parent


def _linha_md(caminho: Path, *chaves: str) -> list[str]:
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        celulas = [c.strip() for c in linha.strip("|").split("|")]
        if all(k in celulas for k in chaves):
            return celulas
    raise KeyError((caminho, chaves))


def rodar() -> list[str]:
    out = []
    # 1. Combined com regime em 2025-2026 (líquido)
    c = _linha_md(A / "carteiras" / "tabelas" / "carteiras_2025_26.md", "BL Combined", "com")
    out.append(f"Combined com regime, 2025–26, acumulado líquido: {c[3]} (texto: +32,6%)")
    # 2. set/2022 (estudo de caso)
    caso = (A / "estudo_caso" / "resultado.md").read_text(encoding="utf-8")
    assert "decisão de 2022-09" in caso and "combined, com regime" in caso
    for ativo in ("VIVT3", "CPFE3", "EGIE3", "VALE3"):
        cel = _linha_md(A / "estudo_caso" / "resultado.md", ativo)
        out.append(f"set/2022 {ativo}: peso {cel[1]}, peso no Ibovespa (renormalizado) {cel[2]}, Q − Π {cel[6]}")
    # 3. exposição setorial: a Combined acentua a inclinação da referência (vs Ibovespa)?
    s = pd.read_csv(A / "setores" / "setores_medios.csv", index_col=0)
    inclinacao = s["BL sem views"] - s["Ibovespa"]
    acentua = (s["BL Combined"] - s["Ibovespa"]).abs() > inclinacao.abs()
    mesmo_lado = ((s["BL Combined"] - s["Ibovespa"]) * inclinacao) > 0
    citados = ["intermediários financeiros", "petróleo gás e biocombustíveis", "mineração", "energia elétrica", "telecomunicações"]
    for setor in citados:
        out.append(f"setor {setor}: Ibov {s.at[setor, 'Ibovespa']:.1%}, referência {s.at[setor, 'BL sem views']:.1%}, "
                   f"Combined {s.at[setor, 'BL Combined']:.1%} -> acentua: {bool(acentua[setor] and mesmo_lado[setor])}")
    todos = s.index[(acentua & mesmo_lado)]
    out.append(f"setores (dos {len(s)}) em que a Combined acentua a inclinação da referência: {len(todos)}")
    # 4. t de MQO do alfa ativo líquido da Combined
    t = (A / "atribuicao_nefin" / "resultado.md").read_text(encoding="utf-8")
    out.append("alfa ativo Combined: " + re.search(r"α = .*?meses\.", t).group(0) + " (texto: t de MQO −1,62)")
    # 5. sensibilidade da Baseline
    g = [_linha_md(A / "sensibilidade" / "tabelas" / "sensibilidade_g_regime.md", "BL Baseline", x)[2] for x in ("1,5", "2,0 (oficial)", "3,0", "4,0")]
    out.append(f"Baseline com regime, g de 1,5 a 4: {g} (texto: 56,4% a 58,1%)")
    b = _linha_md(A / "sensibilidade" / "tabelas" / "sensibilidade_custo_por_perna.md", "BL Baseline", "100 bps")[2]
    r = _linha_md(A / "sensibilidade" / "tabelas" / "sensibilidade_custo_por_perna.md", "BL sem views", "100 bps")[2]
    num = lambda x: float(x.replace("%", "").replace(",", ".").replace("+", ""))  # noqa: E731
    out.append(f"100 bps: Baseline {b}, referência {r}, distância {num(r) - num(b):.1f} pontos (texto: 16,9)".replace(".", ",", 1))
    return out


if __name__ == "__main__":
    print("\n".join(rodar()))
