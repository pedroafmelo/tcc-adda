"""Construção do painel real (ativo, data): junta trends, macro, vix,
preço/volume, fundamentos e fluxo de capital estrangeiro no formato que
mega_brain/contract.py espera (ver mega_brain/knowledge_base/schema.md e
.claude/etapa_2_status.md para o histórico das decisões)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from data_extraction import config as data_config

RAIZ = Path(__file__).resolve().parent.parent
DATA_RAW = RAIZ / "data" / "raw"
PASTA_PVF = DATA_RAW / "preco_volume_fundamentos"

# Lag de divulgação: usado quando `DtDvlg` está vazio ou vem com valor
# implausível (a planilha real tem um outlier de ~3000 dias numa linha).
LAG_FALLBACK_DIAS = 90
LAG_SUSPEITO_DIAS = 200

MESES_PT = {
    "Jan": "01", "Fev": "02", "Mar": "03", "Abr": "04", "Mai": "05", "Jun": "06",
    "Jul": "07", "Ago": "08", "Set": "09", "Out": "10", "Nov": "11", "Dez": "12",
}

# Posição (não nome!) das colunas em fundamentos.csv -- os headers vêm com
# encoding quebrado e célula mesclada, posição é a única coisa confiável.
_COL_ATIVO = 0
_COL_DATA_BAL = 9
_COL_DTDVLG = 20
_COLUNAS_FUNDAMENTOS = {
    2: "valor_mercado",
    3: "p_l",
    15: "p_vpa",
    16: "roe",
    17: "margem_liquida",
    18: "divida_liquida_patrimonio",
    19: "receita_liquida",
}

# Séries diárias de macro: taxa (compõe/acumula no mês) vs. nível (último
# valor do mês). Ver .claude/etapa_2_status.md -- cdi/selic_diaria são taxa
# diária, não dá pra tratar igual a selic_meta/ptax (que são nível).
_SERIES_TAXA_DIARIA = ("cdi", "selic_diaria")
_SERIES_NIVEL_DIARIO = ("selic_meta", "usd_brl_ptax")
_SERIES_JA_MENSAL = ("ipca", "igpm")


def _slug(texto: str) -> str:
    """Remove acento e espaço: 'inflação' -> 'inflacao'."""
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\W+", "_", sem_acento.strip().lower()).strip("_")


def _mes_inicio(datas) -> np.ndarray:
    """Normaliza qualquer data pro dia 1 do mês (convenção do painel)."""
    return pd.DatetimeIndex(datas).values.astype("datetime64[M]")


def _ultimo_arquivo(pasta: Path, padrao: str) -> Path:
    arquivos = sorted(pasta.glob(padrao))
    if not arquivos:
        raise FileNotFoundError(f"nenhum arquivo '{padrao}' em {pasta}")
    return arquivos[-1]


def _limpar_ticker(ativo_bruto: str) -> str:
    """'PETR4<XBSP>' -> 'PETR4' (mesma regra de data_extraction/build_universo.py)."""
    return re.sub(r"<[^>]*>", "", str(ativo_bruto)).strip()


def _acumular_taxa_diaria(valores_pct: pd.Series) -> float:
    """Fator de acumulação de uma taxa diária em %: prod(1 + v/100) - 1, em %.
    É a forma certa de levar CDI/Selic diária pra mensal -- não é média
    nem último valor, é composição de juros."""
    return ((1 + valores_pct / 100).prod() - 1) * 100


# --------------------------------------------------------------------------
# Trends
# --------------------------------------------------------------------------


def carregar_trends(universo: list) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pivot do trends por categoria.

    Retorna (por_ativo, macro): `por_ativo` tem índice (ativo, data) com
    trends_empresa/trends_ticker/trends_setor; `macro` tem índice só `data`
    (broadcast) com trends_macro_<termo>.
    """
    bruto = pd.read_parquet(_ultimo_arquivo(DATA_RAW / "trends", "trends_*.parquet")).copy()
    bruto["data"] = _mes_inicio(bruto["data"])

    diretos = bruto[bruto["categoria"].isin(["empresa", "ticker"])]
    pivot_diretos = diretos.pivot_table(
        index=["ticker_ativo", "data"], columns="categoria", values="valor", aggfunc="mean"
    ).rename(columns={"empresa": "trends_empresa", "ticker": "trends_ticker"})
    pivot_diretos.index.names = ["ativo", "data"]

    mapa_setor = {a.ticker: a.termo_setorial for a in universo if a.termo_setorial}
    setor_bruto = bruto[bruto["categoria"] == "setor"][["termo", "data", "valor"]]
    linhas_setor = []
    for ticker, termo in mapa_setor.items():
        sub = setor_bruto[setor_bruto["termo"] == termo]
        if not sub.empty:
            linhas_setor.append(sub.assign(ativo=ticker))
    if linhas_setor:
        pivot_setor = (
            pd.concat(linhas_setor, ignore_index=True)
            .rename(columns={"valor": "trends_setor"})
            .set_index(["ativo", "data"])[["trends_setor"]]
        )
    else:
        pivot_setor = pd.DataFrame(
            columns=["trends_setor"],
            index=pd.MultiIndex.from_tuples([], names=["ativo", "data"]),
        )

    por_ativo = pivot_diretos.join(pivot_setor, how="outer")

    macro_bruto = bruto[bruto["categoria"] == "macro"][["termo", "data", "valor"]]
    macro = macro_bruto.pivot_table(index="data", columns="termo", values="valor", aggfunc="mean")
    macro.columns = [f"trends_macro_{_slug(c)}" for c in macro.columns]
    macro.index.name = "data"

    return por_ativo, macro


# --------------------------------------------------------------------------
# Macro e VIX
# --------------------------------------------------------------------------


def carregar_macro() -> pd.DataFrame:
    """cdi/selic_diaria: acumulados no mês (taxa diária). selic_meta/ptax:
    último valor do mês (nível). ipca/igpm: já mensais, usa direto. Índice:
    só `data` (broadcast pra todo ativo depois)."""
    colunas = {}

    for nome in _SERIES_TAXA_DIARIA:
        df = pd.read_parquet(_ultimo_arquivo(DATA_RAW / "macro", f"{nome}_*.parquet")).copy()
        df["ano_mes"] = _mes_inicio(df["data"])
        colunas[nome] = df.groupby("ano_mes")["valor"].apply(_acumular_taxa_diaria)

    for nome in (*_SERIES_NIVEL_DIARIO, *_SERIES_JA_MENSAL):
        df = pd.read_parquet(_ultimo_arquivo(DATA_RAW / "macro", f"{nome}_*.parquet")).copy()
        df["ano_mes"] = _mes_inicio(df["data"])
        colunas[nome] = df.groupby("ano_mes")["valor"].last()

    resultado = pd.DataFrame(colunas)
    resultado.index.name = "data"
    return resultado


def carregar_vix() -> pd.Series:
    """Fechamento do VIX, último valor do mês (nível). Broadcast."""
    df = pd.read_parquet(_ultimo_arquivo(DATA_RAW / "vix", "vix_*.parquet")).copy()
    df["ano_mes"] = _mes_inicio(df["data"])
    serie = df.groupby("ano_mes")["close"].last()
    serie.index.name = "data"
    serie.name = "vix"
    return serie


# --------------------------------------------------------------------------
# Fluxo de capital estrangeiro
# --------------------------------------------------------------------------


def carregar_fluxo_estrangeiro() -> pd.Series:
    """Fluxo líquido do investidor estrangeiro na B3, somado por mês (é
    variável de fluxo, não nível -- soma, igual volume).

    A planilha (uma aba por ano) tem cabeçalho mesclado no Excel -- os nomes
    de coluna que o pandas gera não são confiáveis. Lê por posição: coluna 1
    = data, coluna 3 = fluxo líquido do DIA (confirmado manualmente contra
    as colunas de acumulado do mês/ano, que também existem na planilha)."""
    caminho = PASTA_PVF / "fluxo_de_capital_estrageiro.xlsx"  # nome real do arquivo (com o typo)
    abas = pd.ExcelFile(caminho).sheet_names

    partes = []
    for aba in abas:
        parte = pd.read_excel(caminho, sheet_name=aba, header=None, skiprows=2, usecols=[1, 3])
        parte.columns = ["data", "fluxo_dia"]
        partes.append(parte)

    fluxo = pd.concat(partes, ignore_index=True)
    fluxo["data"] = pd.to_datetime(fluxo["data"], dayfirst=True, errors="coerce")
    fluxo = fluxo.dropna(subset=["data"])
    # datas implausíveis (erro de digitação na planilha original, ex.: ano
    # 2109) -- descarta, não faz sentido pro painel de qualquer forma
    fluxo = fluxo[(fluxo["data"] >= "2015-01-01") & (fluxo["data"] <= pd.Timestamp.today())]

    fluxo["ano_mes"] = _mes_inicio(fluxo["data"])
    serie = fluxo.groupby("ano_mes")["fluxo_dia"].sum()
    serie.index.name = "data"
    serie.name = "fluxo_estrangeiro"
    return serie


# --------------------------------------------------------------------------
# Preço / volume
# --------------------------------------------------------------------------


def carregar_preco_volume(universo: list) -> pd.DataFrame:
    """preco (fechamento ajustado) e volume_financeiro, indexado por
    (ativo, data). Já vem mensal no arquivo, formato "Jan-2008"."""
    bruto = pd.read_csv(PASTA_PVF / "preco_volume.csv", encoding="latin1")
    colunas = bruto.columns
    bruto = bruto.rename(
        columns={
            colunas[0]: "ativo_bruto",
            colunas[1]: "data_texto",
            colunas[2]: "preco",
            colunas[3]: "q_negs",
            colunas[4]: "volume_financeiro",
        }
    )

    bruto["ativo"] = bruto["ativo_bruto"].map(_limpar_ticker)
    tickers_validos = {a.ticker for a in universo}
    bruto = bruto[bruto["ativo"].isin(tickers_validos)]

    partes_data = bruto["data_texto"].str.split("-", n=1, expand=True)
    mes_num = partes_data[0].map(MESES_PT)
    bruto["data"] = pd.to_datetime(partes_data[1] + "-" + mes_num + "-01", format="%Y-%m-%d")

    for col in ("preco", "volume_financeiro"):
        bruto[col] = pd.to_numeric(bruto[col].replace("-", np.nan), errors="coerce")

    return bruto.set_index(["ativo", "data"])[["preco", "volume_financeiro"]].sort_index()


# --------------------------------------------------------------------------
# Fundamentos (point-in-time via merge_asof)
# --------------------------------------------------------------------------


def carregar_fundamentos(universo: list) -> pd.DataFrame:
    """P/L, P/VPA, ROE, margem líquida, DL/PL, receita líquida, valor de
    mercado -- com a data em que cada trimestre ficou disponível
    publicamente (`disponivel_em`), pronta pra um merge_asof point-in-time
    em construir_painel()."""
    bruto = pd.read_csv(PASTA_PVF / "fundamentos.csv", encoding="latin1")
    colunas = bruto.columns

    renome = {
        colunas[_COL_ATIVO]: "ativo_bruto",
        colunas[_COL_DATA_BAL]: "data_bal",
        colunas[_COL_DTDVLG]: "data_divulgacao",
    }
    renome.update({colunas[i]: nome for i, nome in _COLUNAS_FUNDAMENTOS.items()})
    bruto = bruto.rename(columns=renome)

    bruto["ativo"] = bruto["ativo_bruto"].map(_limpar_ticker)
    tickers_validos = {a.ticker for a in universo}
    bruto = bruto[bruto["ativo"].isin(tickers_validos)]

    for col in ("data_bal", "data_divulgacao"):
        bruto[col] = pd.to_datetime(bruto[col].replace("-", np.nan), errors="coerce")
    for col in _COLUNAS_FUNDAMENTOS.values():
        bruto[col] = pd.to_numeric(bruto[col].replace("-", np.nan), errors="coerce")

    # DL/PL vem em % do Economática (confirmado na plataforma). Quando o
    # patrimônio líquido da empresa está perto de zero (ex.: empresa em
    # recuperação judicial), a razão explode matematicamente (visto na base:
    # de -24436% a +17910%) -- isso contaminaria o z-score cross-sectional
    # do mês inteiro em normalizar_cross_sectional, não só a linha da
    # empresa. Vira NaN além de ±500% (~2% das linhas, ainda permite
    # alavancagem bem alta antes de cortar).
    limite = bruto["divida_liquida_patrimonio"].abs() > 500
    bruto.loc[limite, "divida_liquida_patrimonio"] = np.nan

    lag_dias = (bruto["data_divulgacao"] - bruto["data_bal"]).dt.days
    lag_suspeito = lag_dias.isna() | (lag_dias > LAG_SUSPEITO_DIAS)
    fallback = bruto["data_bal"] + pd.Timedelta(days=LAG_FALLBACK_DIAS)
    bruto["disponivel_em"] = bruto["data_divulgacao"].where(~lag_suspeito, fallback)

    bruto = bruto.dropna(subset=["disponivel_em", "data_bal"])
    colunas_finais = ["ativo", "disponivel_em", *_COLUNAS_FUNDAMENTOS.values()]
    return bruto[colunas_finais].sort_values(["ativo", "disponivel_em"]).reset_index(drop=True)


# --------------------------------------------------------------------------
# Janelas de validação (protocolo do projeto -- não reinventar, ver
# .claude/etapa_2.md seção 7 e .claude/etapa_3.md)
# --------------------------------------------------------------------------

# Descoberta: única janela onde IC/Sharpe podem influenciar decisão (aceitar
# candidata, dar feedback pro MIPRO). Avaliação: só pra reportar resultado
# final das 4 configurações -- nenhuma decisão pode olhar pra ela.
JANELA_DESCOBERTA = ("2019-01-01", "2021-12-31")
JANELA_AVALIACAO = ("2022-01-01", "2024-12-31")


def filtrar_janela(serie: pd.Series, inicio: str, fim: str) -> pd.Series:
    """Recorta uma Series indexada por (ativo, data) pro intervalo [inicio, fim].

    Usado só na hora de *pontuar* (calcular IC/Sharpe) -- o painel usado pra
    calcular a feature em si continua completo, senão uma janela de rolling
    perto do início da janela de descoberta ficaria sem histórico suficiente.
    """
    datas = serie.index.get_level_values("data")
    return serie[(datas >= inicio) & (datas <= fim)]


# --------------------------------------------------------------------------
# Montagem final
# --------------------------------------------------------------------------


def construir_painel() -> pd.DataFrame:
    """Junta tudo no DataFrame único (MultiIndex ativo/data) que
    mega_brain/contract.py espera."""
    universo = data_config.carregar_universo()
    tickers = [a.ticker for a in universo]

    trends_ativo, trends_macro = carregar_trends(universo)
    macro = carregar_macro()
    vix = carregar_vix()
    fluxo = carregar_fluxo_estrangeiro()
    preco_volume = carregar_preco_volume(universo)
    fundamentos = carregar_fundamentos(universo)

    # Eixo de datas: limitado pela fonte mais restritiva (Trends).
    datas_trends = trends_ativo.index.get_level_values("data")
    data_inicio = datas_trends.min()
    data_fim = min(datas_trends.max(), macro.index.max(), vix.index.max())
    datas = pd.date_range(data_inicio, data_fim, freq="MS")

    indice = pd.MultiIndex.from_product([tickers, datas], names=["ativo", "data"])
    painel = pd.DataFrame(index=indice)

    painel = painel.join(trends_ativo, how="left")
    painel = painel.join(trends_macro, on="data", how="left")
    painel = painel.join(macro, on="data", how="left")
    painel = painel.join(vix, on="data", how="left")
    painel = painel.join(fluxo, on="data", how="left")
    painel = painel.join(preco_volume, how="left")

    # Fundamentos: merge_asof point-in-time -- pra cada (ativo, mês), pega o
    # trimestre mais recente já divulgado até aquele mês. merge_asof exige
    # que as duas colunas de data tenham exatamente a mesma resolução de
    # datetime64 (ns) -- por isso o astype explícito nas duas pontas.
    # merge_asof com `by` ainda exige a coluna "on" globalmente ordenada (não
    # só ordenada dentro de cada grupo de ativo) -- por isso o sort é só por
    # "data"/"disponivel_em", não por ["ativo", "data"].
    grade = painel.index.to_frame(index=False).sort_values("data")
    grade["data"] = grade["data"].astype("datetime64[ns]")
    fundamentos = fundamentos.copy()
    fundamentos["disponivel_em"] = fundamentos["disponivel_em"].astype("datetime64[ns]")
    fundamentos = fundamentos.sort_values("disponivel_em")
    combinado = pd.merge_asof(
        grade,
        fundamentos,
        left_on="data",
        right_on="disponivel_em",
        by="ativo",
        direction="backward",
    ).set_index(["ativo", "data"])[list(_COLUNAS_FUNDAMENTOS.values())]
    painel = painel.join(combinado, how="left")

    return painel.sort_index()
