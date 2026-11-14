"""Experimento (não oficial): varre janelas de volatilidade móvel (3, 6, 12
meses) das variações + dispersão do Ibovespa, cruzando com K=2 e K=3 --
exploração sistemática, não um teste único. NÃO sobrescreve os resultados
oficiais (`regime_final.*`). Ver .claude/etapa_4_status.md e
regime/resultados/experimento_dispersao_ibov.md pro contexto."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from mega_brain import painel as painel_mod
from regime import dados, sjm

RESULTADOS = Path(__file__).resolve().parent / "resultados"

JANELAS_VOL_MOVEL = (3, 6, 12)
VALORES_K = (2, 3)


def montar_serie_estendida(panel: pd.DataFrame, janela_vol_movel: int) -> pd.DataFrame:
    serie_base = dados.extrair_serie_mercado(panel)
    dispersao = dados.calcular_dispersao_ibov(panel)

    candidatas_vol_movel = [
        serie_base["delta_cdi"],
        serie_base["retorno_usd_brl"],
        serie_base["delta_trends_crise"],
        dispersao,
    ]
    vols_moveis = [
        dados.calcular_volatilidade_movel(s, janela=janela_vol_movel) for s in candidatas_vol_movel
    ]

    serie = serie_base.join(dispersao, how="left")
    for vol in vols_moveis:
        serie = serie.join(vol, how="left")
    return serie.dropna()


def _resumo_blocos(labels: pd.Series) -> str:
    bloco = (labels != labels.shift()).cumsum()
    resumo = labels.groupby(bloco).agg(
        estado="first", inicio=lambda s: s.index.min(), fim=lambda s: s.index.max(), meses="size"
    )
    return resumo.to_string(index=False)


def rodar_varredura() -> list[dict]:
    panel = painel_mod.construir_painel()
    resultados = []

    for janela in JANELAS_VOL_MOVEL:
        serie = montar_serie_estendida(panel, janela)
        treino_proc, completo_proc = sjm.preparar_dados(serie)
        retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]

        for k in VALORES_K:
            grade = sjm.escolher_hiperparametros(treino_proc, retorno_treino, n_components=k)
            validos = grade[grade["valido"]]
            # candidato de maior separação entre os que tem persistencia
            # "razoavel" (>= 10 meses) -- evita repetir o erro de pegar o
            # jump_penalty mais baixo só porque bate o filtro minimo de 3.
            razoaveis = validos[validos["persistencia_meses"] >= 10]
            escolhido = (razoaveis if not razoaveis.empty else validos).iloc[0]

            modelo = sjm.ajustar_modelo_final(
                treino_proc,
                retorno_treino,
                n_components=k,
                jump_penalty=float(escolhido["jump_penalty"]),
                max_feats=float(escolhido["max_feats"]),
            )
            labels = pd.Series(np.asarray(modelo.labels_), index=treino_proc.index)

            resultados.append(
                {
                    "janela_vol_movel": janela,
                    "k": k,
                    "jump_penalty": float(escolhido["jump_penalty"]),
                    "max_feats": float(escolhido["max_feats"]),
                    "persistencia_meses": float(escolhido["persistencia_meses"]),
                    "separacao": float(escolhido["separacao"]),
                    "feat_weights": modelo.feat_weights.sort_values(ascending=False).round(3).to_dict(),
                    "blocos": _resumo_blocos(labels),
                }
            )

    RESULTADOS.mkdir(exist_ok=True)
    with open(RESULTADOS / "experimento_cientista_varredura.json", "w") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)

    return resultados


if __name__ == "__main__":
    resultados = rodar_varredura()
    for r in resultados:
        print(f"=== janela={r['janela_vol_movel']} meses, K={r['k']} "
              f"(jump_penalty={r['jump_penalty']}, max_feats={r['max_feats']}, "
              f"persistencia={r['persistencia_meses']:.1f}, separacao={r['separacao']:.3f}) ===")
        print("top features:", dict(list(r["feat_weights"].items())[:4]))
        print(r["blocos"])
        print()
