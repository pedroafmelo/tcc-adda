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
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)

# Erros transitórios: valem retry e contam pro circuit breaker (não derrubam o
# run). Além do rate limit, quedas de rede (ConnectionError/Timeout).
_ERROS_TRANSIENTES = (
    utils.ErroRateLimit,
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
)


def construir_keywords(
    universo: list[config.Ativo],
    termos_macro: list[str],
    categorias: tuple[str, ...] = config.TRENDS_CATEGORIAS,
) -> list[dict]:
    """Monta a lista de termos por categoria, deduplicando termos repetidos.

    Categorias possíveis: "empresa"/"ticker" (1 por ativo), "setor" (compartilhado
    entre ativos -> deduplicado, ``ticker_ativo`` None) e "macro". Termos idênticos
    entram uma vez só (economiza quota; o setor "banco" não repete por banco). O
    vínculo definitivo termo↔ativo mora no CSV do universo — ``ticker_ativo`` aqui
    é apenas uma dica para os termos 1:1.
    """
    kws: list[dict] = []
    vistos: set[tuple[str, str]] = set()

    def _add(termo: str, categoria: str, ticker_ativo: str | None) -> None:
        termo = (termo or "").strip()
        if not termo:  # ignora termos vazios (ex.: setor ausente no universo)
            return
        chave = (termo, categoria)
        if chave in vistos:
            return
        vistos.add(chave)
        kws.append({"termo": termo, "categoria": categoria, "ticker_ativo": ticker_ativo})

    for ativo in universo:
        if "empresa" in categorias:
            _add(ativo.empresa, "empresa", ativo.ticker)
        if "ticker" in categorias:
            _add(ativo.ticker, "ticker", ativo.ticker)
        if "setor" in categorias:
            _add(ativo.termo_setorial, "setor", None)
    if "macro" in categorias:
        for termo in termos_macro:
            _add(termo, "macro", None)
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
    delay_normal = config.DELAY_NORMAL  # Google precisa de paciência entre chamadas

    def __init__(self) -> None:
        self._client = TrendReq(
            hl=config.HL,
            tz=180,
            timeout=config.TRENDS_TIMEOUT,
            requests_args={"headers": {"User-Agent": config.TRENDS_USER_AGENT}},
        )

    @utils.retry_com_backoff(_ERROS_TRANSIENTES, logger=logger)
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
        if ponto.get("partial_data"):  # mês incompleto -> descarta o ponto parcial
            continue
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
    delay_normal = config.SERPAPI_DELAY

    def __init__(self, api_key: str, url: str = config.SERPAPI_URL) -> None:
        self._api_key = api_key
        self._url = url

    @utils.retry_com_backoff(
        _ERROS_TRANSIENTES,
        tentativas=config.SERPAPI_RETRY_TENTATIVAS,
        delay_inicial=config.SERPAPI_RETRY_DELAY,
        logger=logger,
    )
    def coletar_lote(self, termos: list[str]) -> pd.DataFrame:
        """Coleta a série de UM termo; 401/403 -> ErroAutenticacao, 429/quota -> retry."""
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
            raise utils.ErroRateLimit("429 no SerpApi (rate limit ou quota esgotada).")
        if resp.status_code == 400:
            # termo inválido/malformado (ex.: '-'): pula sem derrubar o run
            logger.warning("SerpApi rejeitou o termo %r (400 Bad Request) — pulando.", termo)
            return pd.DataFrame()
        if resp.status_code >= 500:
            raise utils.ErroRateLimit(f"SerpApi {resp.status_code} (erro de servidor).")
        resp.raise_for_status()
        dados = resp.json()
        erro = dados.get("error")
        if erro:  # SerpApi devolve erros no corpo (chave inválida, quota, etc.)
            if any(t in erro.lower() for t in ("api_key", "invalid", "unauthorized")):
                raise utils.ErroAutenticacao(f"SerpApi: {erro} (verifique SERPAPI_KEY).")
            raise utils.ErroRateLimit(f"SerpApi retornou erro: {erro}")
        return _serpapi_para_wide(dados, termo)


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


def _caminho_cache(termo: str, timeframe: str = config.TIMEFRAME) -> Path:
    """Caminho de cache por termo + timeframe (SEM a data de execução).

    Sem a data no nome, a coleta ACUMULA entre execuções e dias — essencial para
    o pull histórico único, que pode levar vários dias / trocas de SERPAPI_KEY sem
    rebaixar o que já veio. O ``timeframe`` entra na chave para não misturar
    granularidades diferentes (ex.: um cache semanal antigo com um mensal novo).
    Para forçar recoleta, apague data/raw/trends/_cache.
    """
    seguro = "".join(c if c.isalnum() else "_" for c in termo)
    tf = "".join(c if c.isalnum() else "_" for c in timeframe)
    return config.DATA_RAW / "trends" / "_cache" / f"{seguro}__{tf}.parquet"


@cronometro("extracao_trends")
def extrair(data_exec: date | None = None, provider=None) -> Path:
    """Executa a extração completa do Google Trends para o universo + macro.

    Usa o provider de config.TRENDS_PROVIDER (lotes de ≤5 no pytrends, 1 termo por
    request no serpapi; ``provider`` pode ser injetado em testes), espaça
    requisições reais, retry em 429 e cache por termo/timeframe/dia. Lotes que
    estouram o rate limit após os retries são logados e PULADOS (não derrubam o
    run). Após ``config.TRENDS_MAX_FALHAS_CONSECUTIVAS`` falhas seguidas (provável
    quota esgotada/bloqueio) o run PARA. Em qualquer caso parcial, o consolidado
    NÃO é gravado e uma nova execução retoma pelos caches já salvos. Só grava o
    resultado longo em data/raw/trends/ quando todos os lotes forem coletados.
    """
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("trends", "trends", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração de trends.", existente)
        return existente

    universo = config.carregar_universo()
    keywords = construir_keywords(universo, config.TERMOS_MACRO, config.TRENDS_CATEGORIAS)
    provider = provider or criar_provider()

    partes: list[pd.DataFrame] = []
    lotes_falhos: list[list[str]] = []
    falhas_consecutivas = 0
    primeiro_fetch = True
    for lote in agrupar_em_lotes(keywords, provider.tamanho_lote):
        termos = [k["termo"] for k in lote]
        cache = _caminho_cache("__".join(termos))
        cache_existente = utils.saida_existe(cache)
        if cache_existente is not None:
            logger.info("Lote em cache (%s); pulando.", termos)
            partes.append(utils.ler_dataframe(cache_existente))
            continue

        # Espaça apenas requisições reais (não dorme antes do 1º fetch nem em
        # cache hits, e não deixa um sleep sobrando após o último lote).
        if not primeiro_fetch:
            espera = random.uniform(*provider.delay_normal)
            logger.info("Aguardando %.1fs antes do próximo lote (rate limit).", espera)
            time.sleep(espera)
        primeiro_fetch = False

        logger.info("Coletando lote: %s", termos)
        try:
            df_wide = provider.coletar_lote(termos)
        except _ERROS_TRANSIENTES as exc:
            lotes_falhos.append(termos)
            falhas_consecutivas += 1
            logger.error(
                "Lote falhou (%s): %s [%d falha(s) consecutiva(s)]. Seguindo; "
                "rode novamente para retomar pelo cache.", exc, termos, falhas_consecutivas,
            )
            if falhas_consecutivas >= config.TRENDS_MAX_FALHAS_CONSECUTIVAS:
                logger.error(
                    "%d falhas consecutivas — provável quota esgotada, bloqueio ou "
                    "rede fora. Parando. Troque a SERPAPI_KEY (se for quota) ou "
                    "verifique a conexão e rode de novo; o cache retoma.",
                    falhas_consecutivas,
                )
                break
            continue
        falhas_consecutivas = 0  # sucesso zera a contagem de falhas seguidas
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
