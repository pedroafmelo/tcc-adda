"""Passo 1 e 2 da Etapa 3: valida o painel e monta a matriz de features (X)
pra uma configuração de candidatas (Baseline/Structured/DSPy/Combined),
reaproveitando o mesmo pipeline de execução e normalização usado na Etapa 2
(mega_brain/validation.py e mega_brain/contract.py) -- garante que o valor
de cada feature na Etapa 3 seja calculado exatamente como foi na hora de
pontuar a candidata."""

from __future__ import annotations

import pandas as pd

from mega_brain import contract, validation


def validar_painel(panel: pd.DataFrame) -> None:
    """Checa os invariantes estruturais que o resto do pipeline (sequências,
    walk-forward) assume. Não checa ausência de nulos -- nulos são esperados
    (cobertura de Trends, lag de divulgação de fundamentos, etc.), só a forma
    do índice."""
    if list(panel.index.names) != ["ativo", "data"]:
        raise ValueError(f"índice do painel deve ser (ativo, data), veio {panel.index.names}")

    if panel.index.duplicated().any():
        raise ValueError("painel tem linhas duplicadas em (ativo, data)")

    if not panel.index.equals(panel.sort_index().index):
        raise ValueError(
            "painel não está ordenado por (ativo, data) -- necessário pro "
            "shift posicional valer como shift de calendário dentro de cada ativo"
        )

    ativos = panel.index.get_level_values("ativo")
    datas = panel.index.get_level_values("data")
    grade_esperada = pd.MultiIndex.from_product(
        [ativos.unique(), datas.unique()], names=["ativo", "data"]
    )
    if len(panel.index) != len(grade_esperada):
        raise ValueError(
            "painel não é uma grade completa (ativo x data) -- esperado "
            f"{len(grade_esperada)} linhas, veio {len(panel.index)}"
        )


def montar_matriz_features(config: list[dict], panel: pd.DataFrame) -> pd.DataFrame:
    """Executa e normaliza cada candidata de uma config (lista de registros
    do manifest, com 'id' e 'code'), monta uma coluna `f_<id>` por candidata
    -- mesmo cálculo usado pra pontuar na Etapa 2.

    Forward-fill por ativo (só usa valor passado, sem look-ahead) antes de
    devolver: `contract.normalizar_cross_sectional` pode zerar a variância
    cross-sectional de um mês inteiro quando o desvio padrão é exatamente 0
    (achado real na Etapa 5 -- meses "mortos" de calendário), o que descarta
    esse mês inteiro em `linhas_completas`. Mesmo tratamento já aplicado ao
    caminho sequencial do LSTM em modelagem/sequencias.py."""
    colunas = {}
    elegivel = contract.elegibilidade(panel)
    for registro in config:
        bruto = validation.executar_candidata(registro["code"], panel)
        colunas[f"f_{registro['id']}"] = contract.normalizar_cross_sectional(bruto, elegivel)
    X = pd.DataFrame(colunas, index=panel.index)
    return X.groupby(level="ativo").ffill()


def filtrar_membros_ibov(serie: pd.Series, panel: pd.DataFrame) -> pd.Series:
    """Restringe `serie` (indexada por ativo, data) só aos meses em que o
    ativo era de fato membro do Ibovespa (`peso_ibov` não-nulo no painel) --
    resolve o universo estático (união histórica de 143 tickers) que o
    painel usa por padrão. Pensado pra rodar em cima das previsões já
    geradas, na hora de pontuar -- não precisa re-treinar nada."""
    membro = panel["peso_ibov"].notna()
    membro = membro.reindex(serie.index, fill_value=False)
    return serie[membro]


def linhas_completas(X: pd.DataFrame, y: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    """Descarta linhas com qualquer feature nula ou alvo nulo -- os 4 modelos
    usam exatamente o mesmo conjunto de linhas válidas, pra comparação justa
    entre eles."""
    validas = X.notna().all(axis=1) & y.notna()
    return X[validas], y[validas]
