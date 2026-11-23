"""Extração de dados macro do Brasil via python-bcb (SGS + câmbio/PTAX) e,
opcionalmente, sidrapy (IPCA detalhado, PIB). Saída em formato longo por série."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from bcb import currency, sgs

from data_extraction import config, utils
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)


def sgs_para_longo(nome: str, df: pd.DataFrame) -> pd.DataFrame:
    """Converte um DataFrame do SGS (índice de datas, 1 coluna) em formato longo."""
    out = df.reset_index()
    out.columns = ["data", "valor"]
    out.insert(0, "serie", nome)
    return out[["serie", "data", "valor"]]


def _janelas(inicio: str, fim: str, anos: int = 9) -> list[tuple[str, str]]:
    """Fatia [inicio, fim] em janelas de no máximo ``anos`` anos.

    A API SGS do BCB aceita no máximo 10 anos por consulta em séries diárias
    (desde mar/2025); usamos 9 por margem. Séries mensais também funcionam assim.
    """
    ini = pd.Timestamp(inicio)
    fim_ts = pd.Timestamp(fim)
    janelas: list[tuple[str, str]] = []
    while ini <= fim_ts:
        prox = min(ini + pd.DateOffset(years=anos), fim_ts)
        janelas.append((ini.strftime("%Y-%m-%d"), prox.strftime("%Y-%m-%d")))
        ini = prox + pd.Timedelta(days=1)
    return janelas


def coletar_sgs(codigos: dict[str, int], inicio: str, fim: str) -> dict[str, pd.DataFrame]:
    """Coleta cada série SGS em janelas de ≤10 anos (isola falhas por série)."""
    resultados: dict[str, pd.DataFrame] = {}
    for nome, codigo in codigos.items():
        try:
            partes = [
                sgs.get({nome: codigo}, start=jini, end=jfim)
                for jini, jfim in _janelas(inicio, fim)
            ]
            df = pd.concat(partes) if partes else pd.DataFrame()
            df = df[~df.index.duplicated(keep="first")].sort_index()
            resultados[nome] = sgs_para_longo(nome, df)
            logger.info("SGS %s (código %d): %d pontos.", nome, codigo, len(df))
        except Exception as exc:  # série indisponível não deve derrubar as demais
            logger.error("Falha ao coletar SGS %s (código %d): %s", nome, codigo, exc)
    return resultados


def coletar_ptax(inicio: str, fim: str) -> pd.DataFrame:
    """Coleta o câmbio USD/BRL (PTAX) via bcb.currency; retorna formato longo.

    currency.get pode retornar mais de uma coluna (ex.: cotação de compra e
    venda). Normaliza para uma única série de valor (usa a de venda quando
    disponível) antes de reformatar para longo.
    """
    df = currency.get("USD", start=inicio, end=fim)
    if df.shape[1] > 1:
        col = "cotacaoVenda" if "cotacaoVenda" in df.columns else df.columns[-1]
        df = df[[col]]
    return sgs_para_longo("usd_brl_ptax", df)


def coletar_sidra() -> dict[str, pd.DataFrame]:
    """Coleta IPCA detalhado e PIB via sidrapy (opcional).

    Se sidrapy não estiver instalado ou falhar, loga aviso e retorna {}.
    """
    try:
        import sidrapy
    except ImportError:
        logger.warning("sidrapy não instalado; pulando SIDRA.")
        return {}

    resultados: dict[str, pd.DataFrame] = {}
    for nome, tabela in config.SIDRA_TABLES.items():
        try:
            bruto = sidrapy.get_table(
                table_code=tabela, territorial_level="1", ibge_territorial_code="all", period="all"
            )
            resultados[nome] = bruto
            logger.info("SIDRA %s (tabela %s): %d linhas.", nome, tabela, len(bruto))
        except Exception as exc:
            logger.error("Falha ao coletar SIDRA %s (tabela %s): %s", nome, tabela, exc)
    return resultados


@cronometro("extracao_macro")
def extrair(data_exec: date | None = None) -> list[Path]:
    """Extrai todas as séries macro; salva um arquivo por série. Idempotente."""
    data_exec = data_exec or date.today()
    salvos: list[Path] = []

    series_longas = coletar_sgs(config.SGS_CODES, config.DATA_INICIO, config.DATA_FIM)
    try:
        series_longas["usd_brl_ptax"] = coletar_ptax(config.DATA_INICIO, config.DATA_FIM)
    except Exception as exc:
        logger.error("Falha ao coletar PTAX: %s", exc)

    for nome, df in series_longas.items():
        destino = utils.caminho_saida("macro", nome, data_exec)
        if utils.saida_existe(destino) is not None:
            logger.info("Série %s já existe; pulando.", nome)
            salvos.append(utils.saida_existe(destino))
            continue
        salvos.append(utils.salvar_dataframe(df, destino))

    for nome, df in coletar_sidra().items():
        destino = utils.caminho_saida("macro", f"sidra_{nome}", data_exec)
        if utils.saida_existe(destino) is not None:
            logger.info("SIDRA %s já existe; pulando.", nome)
            salvos.append(utils.saida_existe(destino))
            continue
        salvos.append(utils.salvar_dataframe(df, destino))

    logger.info("Macro: %d arquivos salvos/verificados.", len(salvos))
    return salvos


if __name__ == "__main__":
    extrair()
