"""Laço de walk-forward genérico -- funciona pra qualquer modelo (RF/
XGBoost/LSTM/GRU) que respeite a interface
`modelo_fn(X_treino, y_treino, X_teste) -> pd.Series`. Isola a única parte
que muda de um modelo pro outro (como treinar/prever), reaproveitando o
mesmo split (modelagem/particao.py) e a mesma pontuação
(modelagem/avaliacao.py) pros 4 modelos."""

from __future__ import annotations

from functools import partial
from typing import Callable, Sequence

import numpy as np
import pandas as pd

from modelagem import arvores, dados, particao, recorrentes, sequencias
from modelagem.particao import JanelaWalkForward

ModeloFn = Callable[[pd.DataFrame, pd.Series, pd.DataFrame], pd.Series]
ModeloSequencialFn = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]

RECORRENTES = ("lstm", "gru")
LOOKBACK = 12


def z_mensal(y, datas) -> np.ndarray:
    """Alvo em z-score dentro de cada mês (ddof=1), só com as linhas dadas
    (as de treino do fold). Mês com < 2 linhas ou desvio 0 -> 0."""
    s = pd.Series(np.asarray(y, dtype=float), index=pd.Index(datas))
    grupo = s.groupby(level=0)
    z = (s - grupo.transform("mean")) / grupo.transform("std")
    return z.replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()


def rodar_walk_forward(
    modelo_fn: ModeloFn, X: pd.DataFrame, y: pd.Series, janelas: list[JanelaWalkForward],
    sementes: Sequence[int] | None = None, padronizar_alvo: bool = False,
) -> pd.Series:
    """Treina e prevê em cada janela (expanding), descartando linhas com
    qualquer feature/alvo nulo -- mesmo conjunto de linhas válidas em treino
    e teste, pros 4 modelos serem comparáveis entre si. Concatena as
    previsões de todos os folds numa única série cobrindo a janela de
    avaliação inteira. v6: `padronizar_alvo` treina no z do mês;
    `sementes` = média das previsões dessas sementes (ensemble)."""
    previsoes = []
    for janela in janelas:
        X_treino, y_treino, X_teste, y_teste = particao.dividir_treino_teste(X, y, janela)
        X_treino, y_treino = dados.linhas_completas(X_treino, y_treino)
        X_teste, y_teste = dados.linhas_completas(X_teste, y_teste)
        if X_treino.empty or X_teste.empty:
            continue
        if padronizar_alvo:
            y_treino = pd.Series(z_mensal(y_treino, y_treino.index.get_level_values("data")), index=y_treino.index)
        if sementes is None:
            previsoes.append(modelo_fn(X_treino, y_treino, X_teste))
        else:
            previsoes.append(pd.concat([modelo_fn(X_treino, y_treino, X_teste, seed=s) for s in sementes], axis=1).mean(axis=1))

    return pd.concat(previsoes).sort_index()


def rodar_walk_forward_sequencial(
    modelo_fn: ModeloSequencialFn,
    X: pd.DataFrame,
    y: pd.Series,
    janelas: list[JanelaWalkForward],
    lookback: int,
    sementes: Sequence[int] | None = None,
    padronizar_alvo: bool = False,
    passar_datas: bool = False,
) -> pd.Series:
    """Equivalente a `rodar_walk_forward`, mas pra LSTM/GRU: monta as
    sequências uma única vez (modelagem/sequencias.py) e usa a mesma máscara
    de treino/teste por data em cada fold -- constrói o histórico de cada
    janela olhando pro X completo, não só pro recorte do fold (senão os
    primeiros meses de cada ano de teste não teriam os `lookback` meses
    anteriores disponíveis)."""
    seqs, alvos, indice = sequencias.construir_sequencias(X, y, lookback)
    datas = indice.get_level_values("data")

    previsoes = []
    rotulos = []
    for janela in janelas:
        mask_treino, mask_teste = particao.mascaras_treino_teste(datas, janela)
        if not mask_treino.any() or not mask_teste.any():
            continue
        y_treino, datas_treino = alvos[mask_treino], datas[mask_treino]
        if padronizar_alvo:
            y_treino = z_mensal(y_treino, datas_treino)
        extra = {"datas_treino": datas_treino} if passar_datas else {}  # validação interna do early stopping
        if sementes is None:
            pred = modelo_fn(seqs[mask_treino], y_treino, seqs[mask_teste], **extra)
        else:  # sequências montadas uma vez; só o treino se repete por semente
            pred = np.mean([modelo_fn(seqs[mask_treino], y_treino, seqs[mask_teste], seed=s, **extra) for s in sementes], axis=0)
        previsoes.append(np.asarray(pred))
        rotulos.append(indice[mask_teste])

    indice_final = rotulos[0]
    for extra in rotulos[1:]:
        indice_final = indice_final.append(extra)

    return pd.Series(np.concatenate(previsoes), index=indice_final).sort_index()


def prever_walk_forward(
    modelo: str, params: dict, X: pd.DataFrame, y: pd.Series, janelas: list[JanelaWalkForward],
    protocolo: dict | None = None, sementes: Sequence[int] | None = None,
) -> pd.Series:
    """Previsões walk-forward de um modelo (RF/XGBoost/LSTM/GRU) -- caminho único
    de tuning, seleção, previsões finais e comparação de modelos.
    Sem `protocolo`: v5 (alvo cru, uma rodada com a semente dos params).
    Com `protocolo` (v6, bloco de configuracao_final.json): alvo z do mês, média
    das `sementes` (padrão: protocolo["sementes_previsao"]) e early stopping nas redes."""
    # resolvido na hora (não no import): arvores.prever_<modelo> ou recorrentes.prever_<modelo>
    fn = getattr(recorrentes if modelo in RECORRENTES else arvores, f"prever_{modelo}")
    if protocolo is None:
        if sementes is not None:
            raise ValueError("sem `protocolo` (v5) não há ensemble: passe a semente em params['seed']")
        fn = partial(fn, **params)
        if modelo in RECORRENTES:
            return rodar_walk_forward_sequencial(fn, X, y, janelas, LOOKBACK)
        return rodar_walk_forward(fn, X, y, janelas)
    sementes = protocolo["sementes_previsao"] if sementes is None else sementes
    padronizar = protocolo["alvo_treino"] == "z_mes"
    if modelo in RECORRENTES:
        fn = partial(fn, **params, parar_cedo=protocolo["early_stopping"])
        return rodar_walk_forward_sequencial(fn, X, y, janelas, LOOKBACK, sementes=sementes,
                                             padronizar_alvo=padronizar, passar_datas=True)
    return rodar_walk_forward(partial(fn, **params), X, y, janelas, sementes=sementes, padronizar_alvo=padronizar)
