"""Ajuste do Sparse Jump Model (Etapa 4, passos 4-5) -- fit e escolha de
hiperparâmetros só com dados até 2021-12 (nunca 2022-mai/2026). Usa a
biblioteca `jumpmodels` (Shu & Mulvey, 2024) -- ver .claude/etapa_4.md.

Decodificação: `.predict_online()` sobre a série contínua (2010-mai/2026), não
`.predict()` -- este último decodifica com um algoritmo tipo Viterbi que
olha a sequência inteira (inclusive o "futuro" dentro do trecho passado),
o que vazaria informação de 2022-mai/2026 pra dentro do próprio rótulo de
2022-mai/2026. Ver exemplo oficial da lib (examples/nasdaq/example.py) e
.claude/etapa_4_status.md para a discussão completa.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from jumpmodels.preprocess import DataClipperStd, StandardScalerPD
from jumpmodels.sparse_jump import SparseJumpModel

from mega_brain import painel

FIM_TREINO = "2021-12-01"  # tudo <= isso pode informar fit e escolha de hiperparâmetros
# Mesma janela de avaliação do projeto (fonte única em painel.JANELA_AVALIACAO);
# aqui o índice é início de mês, então o fim vira o 1º dia do último mês.
INICIO_AVALIACAO = painel.JANELA_AVALIACAO[0]
FIM_AVALIACAO = str(pd.Timestamp(painel.JANELA_AVALIACAO[1]).to_period("M").to_timestamp().date())


def preparar_dados(serie_mercado: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Recorta o treino (<=2021-12) e devolve (treino_padronizado,
    serie_completa_padronizada) -- clipping (3 desvios) e padronização
    ajustados SÓ no treino, aplicados depois na série inteira (pro
    predict_online continuar a partir de 2022 sem descontinuidade)."""
    return preparar_dados_com_transformadores(serie_mercado)[:2]


def preparar_dados_com_transformadores(serie_mercado: pd.DataFrame):
    """Igual a `preparar_dados`, devolvendo também o clipper e o scaler ajustados
    (persistidos nos artefatos para decodificar meses novos)."""
    treino = serie_mercado.loc[:FIM_TREINO]

    clipper = DataClipperStd(mul=3.0)
    scaler = StandardScalerPD()
    treino_proc = scaler.fit_transform(clipper.fit_transform(treino))
    completo_proc = scaler.transform(clipper.transform(serie_mercado))

    return treino_proc, completo_proc, clipper, scaler


def regime_online(artefato: dict, serie_mercado: pd.DataFrame) -> pd.Series:
    """Regime (0 calmo, 1 estresse) de cada mês da série, decodificado online
    (causal) pelo SJM persistido -- cada mês usa só os dados até ele."""
    serie = serie_mercado[artefato["colunas"]]
    proc = artefato["scaler"].transform(artefato["clipper"].transform(serie))
    return artefato["modelo"].predict_online(proc)


def _persistencia_media(labels: np.ndarray) -> float:
    """Duração média (em meses) de cada trecho contínuo no mesmo regime --
    filtro de sanidade contra soluções que trocam de estado toda hora."""
    transicoes = (labels[1:] != labels[:-1]).sum()
    return len(labels) / (transicoes + 1)


def _separacao(X: pd.DataFrame, labels: np.ndarray) -> float:
    """Razão variância entre-regimes / variância total, no espaço
    padronizado (não pesado pelas features esparsas) -- quanto maior, mais
    distintos os regimes são de fato."""
    total = ((X - X.mean()) ** 2).sum().sum()
    entre = 0.0
    for label in np.unique(labels):
        grupo = X[labels == label]
        entre += len(grupo) * ((grupo.mean() - X.mean()) ** 2).sum()
    return entre / total


def escolher_hiperparametros(
    treino_proc: pd.DataFrame,
    retorno_treino: pd.Series,
    n_components: int = 2,
    grade_jump_penalty=(0, 1, 2, 5, 10, 20, 50),
    grade_max_feats=(2, 3, 4, 6, 8),
    persistencia_minima: float = 3.0,
    random_state: int = 42,
) -> pd.DataFrame:
    """Grid search só no treino: devolve todos os candidatos (com
    persistência e separação), ordenados com os válidos (persistência >=
    mínima) primeiro e, dentro deles, por separação decrescente."""
    candidatos = []
    for jump_penalty in grade_jump_penalty:
        for max_feats in grade_max_feats:
            modelo = SparseJumpModel(
                n_components=n_components,
                jump_penalty=jump_penalty,
                max_feats=max_feats,
                random_state=random_state,
            )
            modelo.fit(treino_proc, ret_ser=retorno_treino, sort_by="cumret")

            labels = np.asarray(modelo.labels_)
            candidatos.append(
                {
                    "jump_penalty": jump_penalty,
                    "max_feats": max_feats,
                    "persistencia_meses": _persistencia_media(labels),
                    "separacao": _separacao(treino_proc, labels),
                    "n_transicoes": int((labels[1:] != labels[:-1]).sum()),
                }
            )

    tabela = pd.DataFrame(candidatos)
    tabela["valido"] = tabela["persistencia_meses"] >= persistencia_minima
    return tabela.sort_values(["valido", "separacao"], ascending=[False, False]).reset_index(drop=True)


def ajustar_modelo_final(
    treino_proc: pd.DataFrame,
    retorno_treino: pd.Series,
    n_components: int,
    jump_penalty: float,
    max_feats: float,
    random_state: int = 42,
) -> SparseJumpModel:
    """Ajusta o modelo final (hiperparâmetros já escolhidos) no treino."""
    modelo = SparseJumpModel(
        n_components=n_components,
        jump_penalty=jump_penalty,
        max_feats=max_feats,
        random_state=random_state,
    )
    modelo.fit(treino_proc, ret_ser=retorno_treino, sort_by="cumret")
    return modelo


def decodificar_avaliacao(modelo: SparseJumpModel, completo_proc: pd.DataFrame) -> pd.Series:
    """Roda `.predict_online()` sobre a série contínua completa (pra manter
    a penalidade de troca coerente entre 2021-12 e 2022-01) e devolve só o
    trecho 2022-mai/2026 -- esse é o resultado oficial, sem look-ahead."""
    labels_online = modelo.predict_online(completo_proc)
    return labels_online.loc[INICIO_AVALIACAO:FIM_AVALIACAO]
