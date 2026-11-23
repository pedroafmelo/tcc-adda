"""Roda a Etapa 4 do início ao fim: extrai a série de mercado, ajusta o SJM
no treino (2010-2021, hiperparâmetros escolhidos manualmente após validar
contra crises conhecidas -- ver .claude/etapa_4_status.md), decodifica a
avaliação (2022-mai/2026, `.predict_online()`, sem look-ahead) e salva os
resultados em regime/resultados/."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from mega_brain import painel as painel_mod
from regime import dados, sjm
from relatorio.tempos import cronometro

RESULTADOS = Path(__file__).resolve().parent / "resultados_v2"  # regime oficial (o que o backtest lê)

# Hiperparâmetros escolhidos no grid search (regime/resultados/grid_search.csv)
# validando contra episódios históricos conhecidos, não só separação/
# persistência abstratas -- ver .claude/etapa_4_status.md seção de decisão.
N_COMPONENTS = 2
JUMP_PENALTY = 5.0
MAX_FEATS = 4.0


@cronometro("regime_sjm")
def rodar_tudo(resultados_dir: Path = RESULTADOS, excluir: list[str] | tuple = ()) -> dict:
    panel = painel_mod.construir_painel()
    serie = dados.extrair_serie_mercado(panel, excluir)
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

    # decode retrospectivo (Viterbi, olha a janela de avaliação inteira de
    # uma vez) -- só pra comparação/discussão no passo 6, NUNCA o sinal
    # oficial que alimenta a Etapa 5 (ver docstring de regime/sjm.py).
    completo_ate_avaliacao = completo_proc.loc[: sjm.FIM_AVALIACAO]
    regime_avaliacao_retrospectivo = modelo.predict(completo_ate_avaliacao).loc[sjm.INICIO_AVALIACAO :]

    resultado = {
        "hiperparametros": {
            "n_components": N_COMPONENTS,
            "jump_penalty": JUMP_PENALTY,
            "max_feats": MAX_FEATS,
        },
        "janela_treino": [str(treino_proc.index.min().date()), str(treino_proc.index.max().date())],
        "janela_avaliacao": [sjm.INICIO_AVALIACAO, sjm.FIM_AVALIACAO],
        "feat_weights": modelo.feat_weights.round(4).to_dict(),
        "retorno_medio_por_estado_treino": {int(k): round(float(v), 5) for k, v in enumerate(modelo.ret_)},
        "vol_por_estado_treino": {int(k): round(float(v), 5) for k, v in enumerate(modelo.vol_)},
        "regime_treino": {str(k.date()): int(v) for k, v in zip(treino_proc.index, np.asarray(modelo.labels_))},
        "regime_avaliacao_online": {str(k.date()): int(v) for k, v in regime_avaliacao_online.items()},
        "regime_avaliacao_retrospectivo": {
            str(k.date()): int(v) for k, v in regime_avaliacao_retrospectivo.items()
        },
    }

    resultados_dir.mkdir(parents=True, exist_ok=True)
    with open(resultados_dir / "regime_final.json", "w") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
    grade.to_csv(resultados_dir / "grid_search.csv", index=False)

    return resultado


def ajustar_para_artefato(panel) -> dict:
    """SJM final (mesmos hiperparâmetros e treino de `rodar_tudo`, sem a grade, que
    é só relatório) com o clipper e o scaler -- o que `adda regime` salva em disco."""
    serie = dados.extrair_serie_mercado(panel)
    treino_proc, _, clipper, scaler = sjm.preparar_dados_com_transformadores(serie)
    retorno_treino = serie.loc[: sjm.FIM_TREINO, "retorno_ibovespa"]
    modelo = sjm.ajustar_modelo_final(treino_proc, retorno_treino, n_components=N_COMPONENTS,
                                      jump_penalty=JUMP_PENALTY, max_feats=MAX_FEATS)
    return {
        "modelo": modelo, "clipper": clipper, "scaler": scaler, "colunas": list(serie.columns),
        "hiperparametros": {"n_components": N_COMPONENTS, "jump_penalty": JUMP_PENALTY, "max_feats": MAX_FEATS},
        "fim_treino": sjm.FIM_TREINO,
    }


if __name__ == "__main__":
    resultado = rodar_tudo()
    print("salvo em", RESULTADOS)
    print("hiperparametros:", resultado["hiperparametros"])
    print("feat_weights:", resultado["feat_weights"])
