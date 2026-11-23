"""Extração dos fatores de risco de elaboração própria (Mkt-Rf, SMB, HML, WML,
IML, BAB -- metodologia NEFIN) do banco do projeto fatores_brasil.

Propósito: substituir o NEFIN na esteira (o SJM da Etapa 4 usa a vol do
fator mercado e o WML), sem depender do atraso de publicação dele."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import sqlalchemy as sa

from data_extraction import config, utils
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)

CONSULTA = """
    SELECT s.data AS data, f.abreviacao AS fator, s.retorno AS retorno
    FROM series_fatores s
    JOIN fatores f ON f.id = s.fator_id
    WHERE f.source = 'propria'
    ORDER BY s.data, f.abreviacao
"""


def coletar_fatores(url: str) -> pd.DataFrame:
    """Retornos diários dos fatores próprios em formato longo: ``data, fator, retorno``."""
    engine = sa.create_engine(url)
    try:
        df = pd.read_sql(CONSULTA, engine)
    finally:
        engine.dispose()
    df["data"] = pd.to_datetime(df["data"])
    return df


@cronometro("extracao_fatores")
def extrair(data_exec: date | None = None) -> Path:
    """Extrai os fatores e salva em data/raw/fatores/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("fatores", "fatores", data_exec, base=config.DATA_RAW)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração dos fatores.", existente)
        return existente

    if not config.DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL não definido: coloque no .env a URL do Postgres do fatores_brasil "
            "(postgresql://usuario:senha@host:porta/banco)."
        )

    df = coletar_fatores(config.DATABASE_URL)
    if df.empty:
        # salvar vazio envenenaria o cache do dia (o próximo run pularia a extração)
        raise RuntimeError("Banco respondeu, mas nenhum fator com source='propria' veio -- confira o DATABASE_URL.")
    real =utils.salvar_dataframe(df, destino)
    logger.info("Fatores salvos em %s (%d linhas, até %s).", real, len(df), df["data"].max().date())
    return real


if __name__ == "__main__":
    extrair()
