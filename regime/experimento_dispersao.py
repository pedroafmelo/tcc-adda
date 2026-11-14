"""Experimento (não oficial): testa se adicionar `dispersao_ibov` (proxy de
estresse doméstico, cross-sectional entre membros reais do Ibovespa) muda os
regimes identificados pelo SJM. NÃO sobrescreve `regime_final.*` -- salva em
arquivos separados. Ver .claude/etapa_4_status.md."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from mega_brain import painel as painel_mod
from regime import dados, sjm

RESULTADOS = Path(__file__).resolve().parent / "resultados"

N_COMPONENTS = 2
# mesmos hiperparâmetros do resultado oficial -- isola o efeito de só
# adicionar a feature nova, sem misturar com uma escolha de hiperparâmetro
# diferente.
JUMP_PENALTY = 5.0
MAX_FEATS = 4.0


def rodar_experimento() -> dict:
    panel = painel_mod.construir_painel()
    serie_base = dados.extrair_serie_mercado(panel)
    dispersao = dados.calcular_dispersao_ibov(panel)
    serie = serie_base.join(dispersao, how="left").dropna()

    treino_proc, completo_proc = sjm.preparar_dados(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]

    grade = sjm.escolher_hiperparametros(treino_proc, retorno_treino, n_components=N_COMPONENTS)

    modelo = sjm.ajustar_modelo_final(
        treino_proc,
        retorno_treino,
        n_components=N_COMPONENTS,
        jump_penalty=JUMP_PENALTY,
        max_feats=MAX_FEATS,
    )
    regime_avaliacao_online = sjm.decodificar_avaliacao(modelo, completo_proc)

    resultado = {
        "colunas": list(serie.columns),
        "hiperparametros": {
            "n_components": N_COMPONENTS,
            "jump_penalty": JUMP_PENALTY,
            "max_feats": MAX_FEATS,
        },
        "feat_weights": modelo.feat_weights.round(4).to_dict(),
        "retorno_medio_por_estado_treino": {int(k): round(float(v), 5) for k, v in enumerate(modelo.ret_)},
        "vol_por_estado_treino": {int(k): round(float(v), 5) for k, v in enumerate(modelo.vol_)},
        "regime_treino": {str(k.date()): int(v) for k, v in zip(treino_proc.index, np.asarray(modelo.labels_))},
        "regime_avaliacao_online": {str(k.date()): int(v) for k, v in regime_avaliacao_online.items()},
    }

    RESULTADOS.mkdir(exist_ok=True)
    with open(RESULTADOS / "experimento_dispersao_ibov.json", "w") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
    grade.to_csv(RESULTADOS / "experimento_dispersao_ibov_grid.csv", index=False)

    return resultado


if __name__ == "__main__":
    resultado = rodar_experimento()
    print("feat_weights:", resultado["feat_weights"])
