"""Extração de Google Trends via pytrends.

IMPORTANTE — escala relativa: os valores 0–100 do Google Trends são relativos à
janela temporal e ao CONJUNTO de termos da requisição. Como respeitamos o limite
de 5 keywords por chamada fazendo batching, cada lote é escalado de forma
independente; portanto valores de lotes diferentes NÃO são diretamente
comparáveis sem normalização adicional (ex.: termo-âncora comum) feita na etapa
de features.
"""

from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

import pandas as pd
from pytrends.request import TrendReq

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


def construir_keywords(universo: list[config.Ativo], termos_macro: list[str]) -> list[dict]:
    """Monta a lista de termos: empresa/ticker/setor por ativo + termos macro."""
    kws: list[dict] = []
    for ativo in universo:
        kws.append({"termo": ativo.empresa, "categoria": "empresa", "ticker_ativo": ativo.ticker})
        kws.append({"termo": ativo.ticker, "categoria": "ticker", "ticker_ativo": ativo.ticker})
        kws.append({"termo": ativo.termo_setorial, "categoria": "setor", "ticker_ativo": ativo.ticker})
    for termo in termos_macro:
        kws.append({"termo": termo, "categoria": "macro", "ticker_ativo": None})
    return kws


def agrupar_em_lotes(itens: list, tamanho: int = config.MAX_KEYWORDS) -> list[list]:
    """Quebra ``itens`` em lotes de no máximo ``tamanho`` (limite do pytrends)."""
    return [itens[i : i + tamanho] for i in range(0, len(itens), tamanho)]


def para_formato_longo(df_wide: pd.DataFrame, meta: list[dict]) -> pd.DataFrame:
    """Converte o interest_over_time (wide) em formato longo com metadados."""
    df = df_wide.drop(columns=["isPartial"], errors="ignore").reset_index()
    df = df.rename(columns={df.columns[0]: "data"})
    longo = df.melt(id_vars="data", var_name="termo", value_name="valor")
    meta_df = pd.DataFrame(meta)
    longo = longo.merge(meta_df, on="termo", how="left")
    return longo[["termo", "categoria", "ticker_ativo", "data", "valor"]]


@utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
def coletar_lote(pytrends: TrendReq, termos: list[str]) -> pd.DataFrame:
    """Coleta um lote de até 5 termos; converte 429 em ErroRateLimit (retry)."""
    try:
        pytrends.build_payload(termos, geo=config.GEO, timeframe=config.TIMEFRAME)
        return pytrends.interest_over_time()
    except Exception as exc:  # pytrends encapsula 429 em TooManyRequestsError
        if "429" in str(exc) or "TooManyRequests" in type(exc).__name__:
            raise utils.ErroRateLimit(str(exc)) from exc
        raise


def _caminho_cache(termo: str, data_exec: date, timeframe: str = config.TIMEFRAME) -> Path:
    """Caminho de cache por termo + timeframe + data de extração.

    O ``timeframe`` entra na chave para não misturar granularidades diferentes
    entre execuções (ex.: um cache semanal antigo com um mensal novo).
    """
    seguro = "".join(c if c.isalnum() else "_" for c in termo)
    tf = "".join(c if c.isalnum() else "_" for c in timeframe)
    return config.DATA_RAW / "trends" / "_cache" / f"{seguro}__{tf}_{data_exec:%Y-%m-%d}.parquet"


def extrair(data_exec: date | None = None) -> Path:
    """Executa a extração completa do Google Trends para o universo + macro.

    Faz batching (≤5 termos), espaça requisições reais, retry em 429 e cache por
    termo/timeframe/dia. Lotes que estouram o rate limit após os retries são
    logados e PULADOS (não derrubam o run); nesse caso o arquivo consolidado NÃO
    é gravado e uma nova execução retoma pelos caches já salvos. Só grava o
    resultado longo em data/raw/trends/ quando todos os lotes forem coletados.
    """
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("trends", "trends", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração de trends.", existente)
        return existente

    universo = config.carregar_universo()
    keywords = construir_keywords(universo, config.TERMOS_MACRO)
    pytrends = TrendReq(
        hl=config.HL,
        tz=180,
        timeout=config.TRENDS_TIMEOUT,
        requests_args={"headers": {"User-Agent": config.TRENDS_USER_AGENT}},
    )

    partes: list[pd.DataFrame] = []
    lotes_falhos: list[list[str]] = []
    primeiro_fetch = True
    for lote in agrupar_em_lotes(keywords):
        termos = [k["termo"] for k in lote]
        cache = _caminho_cache("__".join(termos), data_exec)
        cache_existente = utils.saida_existe(cache)
        if cache_existente is not None:
            logger.info("Lote em cache (%s); pulando.", termos)
            partes.append(utils.ler_dataframe(cache_existente))
            continue

        # Espaça apenas requisições reais (não dorme antes do 1º fetch nem em
        # cache hits, e não deixa um sleep sobrando após o último lote).
        if not primeiro_fetch:
            espera = random.uniform(*config.DELAY_NORMAL)
            logger.info("Aguardando %.1fs antes do próximo lote (rate limit).", espera)
            time.sleep(espera)
        primeiro_fetch = False

        logger.info("Coletando lote: %s", termos)
        try:
            df_wide = coletar_lote(pytrends, termos)
        except utils.ErroRateLimit as exc:
            logger.error(
                "Lote falhou por rate limit após retries (%s): %s. Seguindo; "
                "rode novamente mais tarde para retomar pelo cache.", exc, termos,
            )
            lotes_falhos.append(termos)
            continue
        if df_wide.empty:
            logger.warning("Lote vazio (sem volume suficiente?): %s", termos)
            continue
        longo = para_formato_longo(df_wide, lote)
        utils.salvar_dataframe(longo, cache)
        partes.append(longo)

    if lotes_falhos:
        logger.warning(
            "%d lote(s) falharam por rate limit: %s. Resultado PARCIAL — o "
            "arquivo consolidado NÃO será gravado; rode novamente mais tarde "
            "(os lotes já coletados estão em cache e serão reaproveitados).",
            len(lotes_falhos), lotes_falhos,
        )
        return destino  # ainda não gravado; a re-execução retoma pelos caches

    if not partes:
        logger.warning("Nenhum dado de trends coletado.")
        resultado = pd.DataFrame(columns=["termo", "categoria", "ticker_ativo", "data", "valor"])
    else:
        resultado = pd.concat(partes, ignore_index=True)
    real = utils.salvar_dataframe(resultado, destino)
    logger.info("Trends salvo em %s (%d linhas).", real, len(resultado))
    return real


if __name__ == "__main__":
    extrair()
