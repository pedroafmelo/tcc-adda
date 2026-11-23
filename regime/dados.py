"""Extração da série de mercado (uma linha por data) pra alimentar o Sparse
Jump Model -- Etapa 4. Diferente do painel (ativo, data) da Etapa 3, aqui
cada coluna já é uma característica do MERCADO como um todo num dado mês."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from mega_brain import painel as painel_mod

# Enxuto anti-colinear (decidido com o usuário) -- colunas já broadcast no
# painel (mesmo valor pra todo ativo no mês).
COLUNAS_PAINEL = ["vix", "cdi", "ipca", "usd_brl_ptax", "trends_macro_crise"]

# cdi, usd_brl_ptax e trends_macro_crise têm tendência secular forte no
# período 2010-2021 (correlação com o tempo de -0.56, +0.94 e +0.66,
# respectivamente -- checado empiricamente, ver .claude/etapa_4_status.md).
# Um Jump Model clusteriza por distância euclidiana: mesmo padronizada, uma
# série com tendência forte domina a distância e o modelo "aprende" só a
# quebra estrutural (ex.: câmbio antes/depois de 2018), não os ciclos de
# estresse recorrentes que queremos capturar. Por isso essas 3 entram como
# variação mês a mês, não como nível -- vix e ipca ficam como nível porque
# são estacionárias no período (correlação com o tempo < 0.03).
COLUNAS_NIVEL = ["vix", "ipca"]
COLUNAS_VARIACAO = ["cdi", "usd_brl_ptax", "trends_macro_crise"]


def _carregar_fatores(caminho: Path | None = None) -> pd.DataFrame:
    """Fatores próprios diários (data_extraction/fatores.py, metodologia
    NEFIN) -> 2 features mensais: volatilidade realizada do fator mercado
    (Mkt-Rf, desvio-padrão dos retornos diários no mês) e retorno composto do
    fator momentum (WML) no mês."""
    caminho = caminho or painel_mod._ultimo_arquivo(painel_mod.DATA_RAW / "fatores", "fatores_*.parquet")
    bruto = pd.read_parquet(caminho)
    diario = bruto.pivot(index="data", columns="fator", values="retorno")
    meses = pd.DatetimeIndex(diario.index).to_period("M").to_timestamp()

    resultado = pd.DataFrame(
        {
            "vol_mercado": diario["Mkt-Rf"].groupby(meses).std(),
            "wml": diario["WML"].groupby(meses).apply(lambda r: (1 + r).prod() - 1),
        }
    )
    resultado.index.name = "data"
    return resultado


def calcular_dispersao_ibov(panel: pd.DataFrame) -> pd.Series:
    """Dispersão cross-sectional de retorno entre os membros REAIS do
    Ibovespa (via `peso_ibov`, composição ponto-no-tempo) em cada mês --
    proxy de estresse doméstico (ativos do índice se descolando uns dos
    outros) que não depende de nenhuma fonte externa nova, só de preço +
    composição já presentes no painel. Candidata experimental (não faz
    parte de COLUNAS_PAINEL/`extrair_serie_mercado` ainda) -- ver
    .claude/etapa_4_status.md, seção "candidata de estresse doméstico"."""
    retorno = panel["preco"].groupby(level="ativo").pct_change()
    membro = panel["peso_ibov"].notna()
    dispersao = retorno[membro].groupby(level="data").std()
    dispersao.name = "dispersao_ibov"
    return dispersao


def calcular_volatilidade_movel(serie: pd.Series, janela: int = 6) -> pd.Series:
    """Volatilidade móvel (desvio-padrão nos últimos `janela` meses) de uma
    série de variação/retorno -- captura o quão turbulenta essa variável
    está recentemente, mais suave mês a mês que olhar só a variação de um
    único mês (o experimento com `dispersao_ibov` mostrou que a versão
    "1 mês só" pode ser ruidosa demais pro jump penalty confiar nela sem
    precisar de um `jump_penalty` baixo -- ver
    regime/resultados/experimento_dispersao_ibov.md). Candidata
    experimental, não faz parte de `extrair_serie_mercado` ainda."""
    resultado = serie.rolling(janela).std()
    resultado.name = f"vol_movel_{serie.name}"
    return resultado


def _serie_sem_dropna(panel: pd.DataFrame, excluir: list[str] | tuple = ()) -> pd.DataFrame:
    """Colapsa o painel (ativo, data) pra 1 linha por data (broadcast) +
    fatores próprios. `retorno_ibovespa` é o retorno REALIZADO terminado em
    `data` (ver comentário do shift -- não confundir com
    `retorno_ibov_futuro`, que é o alvo usado na Etapa 3). `delta_cdi`,
    `retorno_usd_brl` e `delta_trends_crise` são variações mês a mês (não
    níveis) -- ver comentário em COLUNAS_VARIACAO."""
    broadcast = panel[COLUNAS_PAINEL].groupby(level="data").mean()

    nivel = broadcast[COLUNAS_NIVEL]
    variacao_cdi = broadcast["cdi"].diff().rename("delta_cdi")
    variacao_ptax = broadcast["usd_brl_ptax"].pct_change().rename("retorno_usd_brl")
    variacao_crise = broadcast["trends_macro_crise"].diff().rename("delta_trends_crise")

    # carregar_ibovespa() devolve, na linha t, o retorno de t pra t+1
    # (convenção "futuro", usada como alvo na Etapa 3). Aqui queremos o
    # retorno que JÁ aconteceu até `data` -- ou seja, de t-1 pra t. Isso é a
    # mesma série deslocada +1: o valor que estava em t-1 passa a valer
    # pra t.
    retorno_ibovespa = painel_mod.carregar_ibovespa().shift(1)
    retorno_ibovespa.name = "retorno_ibovespa"

    fatores = _carregar_fatores()

    serie_mercado = (
        nivel.join(variacao_cdi)
        .join(variacao_ptax)
        .join(variacao_crise)
        .join(retorno_ibovespa, how="left")
        .join(fatores, how="left")
    )
    # diff/pct_change geram 1 NaN na primeira linha (2010-01); ipca tem 1 na
    # ponta mais recente (ainda não divulgado) -- ambos de borda, sem custo.
    # `excluir`: variáveis tiradas da série (ablação, ex. ["delta_trends_crise"])
    return serie_mercado.drop(columns=list(excluir)).sort_index()


def extrair_serie_mercado(panel: pd.DataFrame, excluir: list[str] | tuple = ()) -> pd.DataFrame:
    """Série mensal das entradas do SJM, só com os meses completos (ver
    `_serie_sem_dropna`)."""
    return _serie_sem_dropna(panel, excluir).dropna()


def entradas_faltando(panel: pd.DataFrame, data: pd.Timestamp) -> list[str]:
    """Entradas do SJM sem valor no mês (o mês sai da série em
    `extrair_serie_mercado` e fica sem regime) -- para o allocate avisar."""
    completa = _serie_sem_dropna(panel)
    if data not in completa.index:
        return ["todas (mês fora do painel)"]
    linha = completa.loc[data]
    return sorted(linha.index[linha.isna()])
