"""Regime com K = 3 estados versus o oficial K = 2 (Orleans #208), com as MESMAS
8 variáveis do regime oficial (fatores próprios) e o mesmo procedimento: grade
de (jump_penalty, max_feats) no treino até 2021, persistência mínima de 3 meses
e separação; e o ajuste com os hiperparâmetros oficiais (lambda = 5,
max_feats = 4) para comparar estados. Não altera o regime oficial. Gera
resultado.md e grade_k3.csv. Uso (da raiz):
uv run python -m analises.regime_k3.rodar"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import painel
from regime import dados, executar, sjm

AQUI = Path(__file__).resolve().parent


def _blocos(rotulos: pd.Series) -> str:
    grupo = (rotulos != rotulos.shift()).cumsum()
    partes = rotulos.groupby(grupo).agg(estado="first", inicio=lambda s: s.index.min(), fim=lambda s: s.index.max())
    return "; ".join(f"{p.estado}: {p.inicio:%m/%Y}–{p.fim:%m/%Y}" for p in partes.itertuples())


def rodar() -> str:
    serie = dados.extrair_serie_mercado(painel.construir_painel())
    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]

    grade = sjm.escolher_hiperparametros(treino_proc, retorno_treino, n_components=3)
    grade.to_csv(AQUI / "grade_k3.csv", index=False)

    linhas_md = []
    estados = {}
    for k in (2, 3):
        modelo = sjm.ajustar_modelo_final(treino_proc, retorno_treino, n_components=k,
                                          jump_penalty=executar.JUMP_PENALTY, max_feats=executar.MAX_FEATS)
        rotulos = pd.Series(np.asarray(modelo.labels_), index=treino_proc.index)
        online = sjm.decodificar_avaliacao(modelo, completo_proc)
        estados[k] = online
        for estado in range(k):
            meses = rotulos == estado
            linhas_md.append(
                f"| K = {k} | {estado} | {int(meses.sum())} | "
                f"{100 * retorno_treino[meses].mean():+.2f}% | {100 * retorno_treino[meses].std():.2f}% | "
                f"{int((online == estado).sum())} |".replace(".", ",")
            )
        linhas_md.append(f"| K = {k} | transições no treino: {int((rotulos.diff().fillna(0) != 0).sum())} | | | | |")
        estados[f"blocos_{k}"] = _blocos(online)

    validos = grade[grade["valido"]]
    md = "\n".join([
        "# Regime com K = 3 versus K = 2 (oficial)", "",
        f"Mesmas 8 variáveis do regime oficial; treino {treino_proc.index.min():%m/%Y}–{treino_proc.index.max():%m/%Y}; "
        f"hiperparâmetros oficiais λ = {executar.JUMP_PENALTY:g}, max_feats = {executar.MAX_FEATS:g}.", "",
        "| K | Estado | Meses no treino | Retorno médio do Ibov no estado | Desvio | Meses na avaliação (2022–mai/26) |",
        "|---|---|---|---|---|---|", *linhas_md, "",
        "## Estados na avaliação (decodificação online)", "",
        f"- K = 2: {estados['blocos_2']}",
        f"- K = 3: {estados['blocos_3']}", "",
        f"## Grade K = 3 (treino): {len(validos)} de {len(grade)} combinações com persistência ≥ 3 meses",
        "", "Detalhe em `grade_k3.csv` (persistência média, separação, transições).", "",
    ])
    (AQUI / "resultado.md").write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    print(rodar())
