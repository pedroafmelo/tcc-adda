"""Extração de Google Trends via provider plugável (pytrends ou SerpApi).

IMPORTANTE — escala relativa: os valores 0–100 do Google Trends são relativos à
janela temporal e ao CONJUNTO de termos da requisição; cada requisição é escalada
de forma independente. Por isso a feature de atenção é pensada POR ATIVO (ex.:
z-score da própria série), que é invariante à escala — o que dispensa comparar
valores entre termos/requisições diferentes.

Providers (config.TRENDS_PROVIDER): "pytrends" (grátis, sujeito a 429, lotes de
até 5 termos) ou "serpapi" (engine google_trends do SerpApi, confiável, 1 termo
por request). Ambos devolvem um DataFrame wide (índice = data, 1 coluna por
termo), consumido igual por para_formato_longo.
"""

from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from pytrends.request import TrendReq

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


def construir_keywords(
    universo: list[config.Ativo], termos_macro: list[str], somente_empresa: bool = False
) -> list[dict]:
    """Monta a lista de termos: empresa/ticker/setor por ativo + termos macro.

    Com ``somente_empresa=True``, emite apenas o nome da empresa por ativo (dropa
    ticker e setor, que costumam vir zerados/ruidosos); os termos macro seguem.
    """
    kws: list[dict] = []
    for ativo in universo:
        kws.append({"termo": ativo.empresa, "categoria": "empresa", "ticker_ativo": ativo.ticker})
        if not somente_empresa:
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


class PytrendsProvider:
    """Coleta via pytrends (grátis; sujeito a 429). Lotes de até 5 termos."""

    tamanho_lote = config.MAX_KEYWORDS

    def __init__(self) -> None:
        self._client = TrendReq(
            hl=config.HL,
            tz=180,
            timeout=config.TRENDS_TIMEOUT,
            requests_args={"headers": {"User-Agent": config.TRENDS_USER_AGENT}},
        )

    @utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
    def coletar_lote(self, termos: list[str]) -> pd.DataFrame:
        """Coleta um lote de até 5 termos; converte 429 em ErroRateLimit (retry)."""
        try:
            self._client.build_payload(termos, geo=config.GEO, timeframe=config.TIMEFRAME)
            return self._client.interest_over_time()
        except Exception as exc:  # pytrends encapsula 429 em TooManyRequestsError
            if "429" in str(exc) or "TooManyRequests" in type(exc).__name__:
                raise utils.ErroRateLimit(str(exc)) from exc
            raise


def _serpapi_para_wide(resposta: dict, termo: str) -> pd.DataFrame:
    """Converte a resposta do engine google_trends (TIMESERIES) do SerpApi em
    DataFrame wide de 1 coluna (índice = data nomeado 'date', coluna = ``termo``).

    Usa ``extracted_value`` (numérico) e o ``timestamp`` unix quando presente.
    Retorna DataFrame vazio se não houver série.
    """
    linha_tempo = (resposta.get("interest_over_time") or {}).get("timeline_data") or []
    datas: list = []
    valores: list = []
    for ponto in linha_tempo:
        vals = ponto.get("values") or []
        if not vals:
            continue
        ts = ponto.get("timestamp")
        data = (
            pd.to_datetime(int(ts), unit="s")
            if ts
            else pd.to_datetime(ponto.get("date"), errors="coerce")
        )
        datas.append(data)
        valores.append(vals[0].get("extracted_value"))
    if not datas:
        return pd.DataFrame()
    return pd.DataFrame({termo: valores}, index=pd.DatetimeIndex(datas, name="date"))


class SerpApiProvider:
    """Coleta via SerpApi (engine google_trends), UM termo por request.

    Um termo por request preserva a resolução de nomes de baixo volume (não são
    esmagados por um nome grande no mesmo lote, na escala inteira 0–100).
    """

    tamanho_lote = 1

    def __init__(self, api_key: str, url: str = config.SERPAPI_URL) -> None:
        self._api_key = api_key
        self._url = url

    @utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
    def coletar_lote(self, termos: list[str]) -> pd.DataFrame:
        """Coleta a série de UM termo; 401/403 -> ErroAutenticacao, 429 -> retry."""
        termo = termos[0]
        params = {
            "engine": "google_trends",
            "q": termo,
            "data_type": "TIMESERIES",
            "geo": config.GEO,
            "hl": config.HL,
            "date": config.TIMEFRAME,
            "api_key": self._api_key,
        }
        resp = requests.get(self._url, params=params, timeout=30)
        if resp.status_code in (401, 403):
            raise utils.ErroAutenticacao(
                "SerpApi negou (%d). Configure SERPAPI_KEY no .env "
                "(conta grátis em serpapi.com)." % resp.status_code
            )
        if resp.status_code == 429:
            raise utils.ErroRateLimit("429 rate limit no SerpApi.")
        resp.raise_for_status()
        return _serpapi_para_wide(resp.json(), termo)


def criar_provider():
    """Instancia o provider de Trends conforme config.TRENDS_PROVIDER."""
    if config.TRENDS_PROVIDER == "serpapi":
        if not config.SERPAPI_KEY:
            raise utils.ErroAutenticacao(
                "SERPAPI_KEY ausente. Copie .env.example para .env e preencha "
                "(conta grátis em serpapi.com)."
            )
        return SerpApiProvider(config.SERPAPI_KEY)
    return PytrendsProvider()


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

    Usa o provider de config.TRENDS_PROVIDER (lotes de ≤5 no pytrends, 1 termo por
    request no serpapi), espaça requisições reais, retry em 429 e cache por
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
    keywords = construir_keywords(
        universo, config.TERMOS_MACRO, somente_empresa=config.TRENDS_SOMENTE_EMPRESA
    )
    provider = criar_provider()

    partes: list[pd.DataFrame] = []
    lotes_falhos: list[list[str]] = []
    primeiro_fetch = True
    for lote in agrupar_em_lotes(keywords, provider.tamanho_lote):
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
            df_wide = provider.coletar_lote(termos)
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
