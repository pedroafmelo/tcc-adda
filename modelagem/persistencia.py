"""Modelos persistidos por bloco anual: "treina e salva" e "carrega e prevê".

Bloco anual: para cada ano Y da avaliação, o modelo é treinado com todos os
meses < Y-01 e prevê os meses de Y. É o mesmo laço de
`orquestracao.rodar_walk_forward(_sequencial)` (protocolo v6: alvo z do mês,
ensemble de sementes, early stopping nas redes), separado em duas metades para
os modelos poderem ser guardados em disco. O caminho oficial não é tocado;
`tests/modelagem/test_persistencia.py` prova que treinar_blocos + prever_blocos
dá exatamente as mesmas previsões que `orquestracao.prever_walk_forward`."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from modelagem import arvores, dados, particao, recorrentes, sequencias
from modelagem.orquestracao import LOOKBACK, RECORRENTES, z_mensal
from modelagem.particao import JanelaWalkForward


def alvo_para_inferencia(y: pd.Series, fim_avaliacao=None) -> pd.Series:
    """Meses depois de `fim_avaliacao` (decisão em tempo real: o retorno seguinte
    ainda não existe ou é parcial) viram 0 só para a linha poder ser prevista --
    basta ter as features. Até lá vale a regra do caminho oficial (só prevê quem
    tem alvo), senão o backtest não reproduziria a v6. Nunca é usado no treino."""
    if fim_avaliacao is None:
        return y
    futuro = y.index.get_level_values("data") > pd.Timestamp(fim_avaliacao)
    return y.where(~futuro, 0.0)


def treinar_blocos(
    modelo: str, params: dict, X: pd.DataFrame, y: pd.Series, janelas: list[JanelaWalkForward], protocolo: dict
) -> dict[int, list]:
    """{ano: [modelo de cada semente de protocolo["sementes_previsao"]]}. Treina o
    bloco mesmo sem linhas de teste ainda (ano futuro); pula só bloco sem treino."""
    sementes = protocolo["sementes_previsao"]
    padronizar = protocolo["alvo_treino"] == "z_mes"
    modelos: dict[int, list] = {}
    if modelo in RECORRENTES:
        seqs, alvos, indice = sequencias.construir_sequencias(X, y, LOOKBACK)
        datas = indice.get_level_values("data")
        for janela in janelas:
            mask_treino, _ = particao.mascaras_treino_teste(datas, janela)
            if not mask_treino.any():
                continue
            y_treino, datas_treino = alvos[mask_treino], datas[mask_treino]
            if padronizar:
                y_treino = z_mensal(y_treino, datas_treino)
            modelos[janela.ano] = [
                recorrentes.treinar_com_parada(modelo, seqs[mask_treino], y_treino, datas_treino, seed=s,
                                               **protocolo["early_stopping"], **params)
                for s in sementes
            ]
        return modelos

    treinar = getattr(arvores, f"treinar_{modelo}")
    for janela in janelas:
        X_treino, y_treino, _, _ = particao.dividir_treino_teste(X, y, janela)
        X_treino, y_treino = dados.linhas_completas(X_treino, y_treino)
        if X_treino.empty:
            continue
        if padronizar:
            y_treino = pd.Series(z_mensal(y_treino, y_treino.index.get_level_values("data")), index=y_treino.index)
        modelos[janela.ano] = [treinar(X_treino, y_treino, seed=s, **params) for s in sementes]
    return modelos


def prever_blocos(
    modelo: str, modelos: dict[int, list], X: pd.DataFrame, y: pd.Series, janelas: list[JanelaWalkForward],
    fim_avaliacao=None,
) -> pd.Series:
    """Previsões (ativo, data) dos meses das `janelas`, cada mês pelo ensemble do
    seu bloco anual. `y` = alvo (decide quais linhas o caminho oficial preveria);
    meses depois de `fim_avaliacao` só exigem features. ATENÇÃO: a GRU em float32
    muda o último dígito conforme o lote -- para reproduzir o backtest, preveja o
    bloco anual inteiro (a mesma janela do caminho oficial) e recorte o mês."""
    faltando = [j.ano for j in janelas if j.ano not in modelos]
    if faltando:
        raise KeyError(f"sem modelo treinado para o(s) ano(s) {faltando}")
    y = alvo_para_inferencia(y, fim_avaliacao)
    partes: list[pd.Series] = []
    if modelo in RECORRENTES:
        seqs, _, indice = sequencias.construir_sequencias(X, y, LOOKBACK)
        datas = indice.get_level_values("data")
        for janela in janelas:
            _, mask_teste = particao.mascaras_treino_teste(datas, janela)
            if not mask_teste.any():
                continue
            pred = np.mean([recorrentes.prever_recorrente(m, seqs[mask_teste]) for m in modelos[janela.ano]], axis=0)
            partes.append(pd.Series(np.asarray(pred), index=indice[mask_teste]))
    else:
        for janela in janelas:
            _, _, X_teste, y_teste = particao.dividir_treino_teste(X, y, janela)
            X_teste, _ = dados.linhas_completas(X_teste, y_teste)
            if X_teste.empty:
                continue
            for m in modelos[janela.ano]:
                if hasattr(m, "estimators_"):  # RF: soma das árvores numa thread, em ordem fixa (determinístico)
                    m.n_jobs = 1
            partes.append(pd.concat([arvores.prever(m, X_teste) for m in modelos[janela.ano]], axis=1).mean(axis=1))
    if not partes:
        return pd.Series(dtype=float, index=pd.MultiIndex.from_tuples([], names=["ativo", "data"]))
    return pd.concat(partes).sort_index()


def salvar(modelos: dict[int, list], pasta: Path) -> None:
    """Um `<ano>.joblib` por bloco, com a lista de modelos (uma por semente).
    shortcut: joblib depende das classes do código e das versões das libs (o
    manifesto dos artefatos registra as versões); trocar por formato nativo de
    cada lib se os artefatos precisarem viver entre versões."""
    pasta.mkdir(parents=True, exist_ok=True)
    for ano, lista in modelos.items():
        joblib.dump(lista, pasta / f"{ano}.joblib", compress=3)


def carregar(pasta: Path) -> dict[int, list]:
    return {int(arquivo.stem): joblib.load(arquivo) for arquivo in sorted(pasta.glob("*.joblib"))}
