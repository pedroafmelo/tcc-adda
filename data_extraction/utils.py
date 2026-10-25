"""Utilitários compartilhados: logging, escrita de saída (parquet/csv),
detecção idempotente de saída existente e retry com backoff + jitter."""

from __future__ import annotations

import functools
import logging
import random
import time
from datetime import date
from pathlib import Path
from typing import Callable

import pandas as pd

from data_extraction import config


class ErroAutenticacao(Exception):
    """Falha de autenticação (401/403) numa API que exige token."""


class ErroRateLimit(Exception):
    """Resposta 429 (rate limit) — elegível para retry com backoff."""


def setup_logging(nome: str) -> logging.Logger:
    """Configura e retorna um logger padronizado (nível INFO)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    return logging.getLogger(nome)


def caminho_saida(fonte: str, nome: str, data: date, base: Path = config.DATA_RAW) -> Path:
    """Monta o caminho de saída ``base/fonte/{nome}_{YYYY-MM-DD}.parquet``."""
    return base / fonte / f"{nome}_{data:%Y-%m-%d}.parquet"


def saida_existe(caminho: Path) -> Path | None:
    """Retorna o arquivo de saída existente (parquet ou csv irmão) ou None."""
    if caminho.exists():
        return caminho
    csv_irmao = caminho.with_suffix(".csv")
    if csv_irmao.exists():
        return csv_irmao
    return None


def salvar_dataframe(df: pd.DataFrame, caminho: Path) -> Path:
    """Salva ``df`` em parquet; se parquet indisponível, cai para csv.

    Cria diretórios pais. Retorna o caminho efetivamente gravado.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    try:
        df.to_parquet(caminho, index=False)
        return caminho
    except ImportError as exc:  # pyarrow/fastparquet ausente
        csv_path = caminho.with_suffix(".csv")
        logging.getLogger(__name__).warning(
            "Parquet indisponível (%s); salvando CSV em %s", exc, csv_path
        )
        df.to_csv(csv_path, index=False)
        return csv_path


def ler_dataframe(caminho: Path) -> pd.DataFrame:
    """Lê um DataFrame de parquet ou csv, escolhendo o leitor pela extensão.

    Complementa ``salvar_dataframe`` (que pode gravar csv como fallback): passe o
    caminho REAL retornado por ``salvar_dataframe`` / ``saida_existe`` para reler
    corretamente, seja qual for o formato em que foi salvo.
    """
    if caminho.suffix == ".csv":
        return pd.read_csv(caminho)
    return pd.read_parquet(caminho)


def retry_com_backoff(
    excecoes: tuple[type[Exception], ...],
    tentativas: int = config.RETRY_TENTATIVAS,
    delay_inicial: float = config.RETRY_DELAY_INICIAL,
    fator: float = config.RETRY_FATOR,
    jitter: float = config.RETRY_JITTER,
    logger: logging.Logger | None = None,
) -> Callable:
    """Decorator: reexecuta a função em ``excecoes`` com backoff exponencial + jitter.

    Faz no mínimo ``tentativas`` chamadas; espera ``delay_inicial`` (× ``fator`` a
    cada rodada) + um jitter aleatório em [0, ``jitter``]. Propaga a última exceção.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            log = logger or logging.getLogger(func.__module__)
            delay = delay_inicial
            ultima_exc: Exception | None = None
            for tentativa in range(1, tentativas + 1):
                try:
                    return func(*args, **kwargs)
                except excecoes as exc:
                    ultima_exc = exc
                    if tentativa == tentativas:
                        break
                    espera = delay + random.uniform(0.0, jitter)
                    log.warning(
                        "Tentativa %d/%d de %s falhou (%s); aguardando %.1fs",
                        tentativa, tentativas, func.__name__, exc, espera,
                    )
                    time.sleep(espera)
                    delay *= fator
            assert ultima_exc is not None
            raise ultima_exc

        return wrapper

    return decorator
