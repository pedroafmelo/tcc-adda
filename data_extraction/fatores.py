"""Extração dos fatores de risco de elaboração própria (Mkt-Rf, SMB, HML, WML,
IML, BAB -- metodologia NEFIN) do endpoint público do projeto Fatores Brasil.

Propósito: substituir o NEFIN na esteira (o SJM da Etapa 4 usa a vol do
fator mercado e o WML), sem depender do atraso de publicação dele. Em
2026-11-23 o endpoint devolveu exatamente o snapshot congelado
`fatores_2026-11-21.parquet` (antes lido do banco)."""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from data_extraction import config, utils
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)

FATORES = ("BAB", "HML", "IML", "Mkt-Rf", "SMB", "WML")
TIMEOUT_S = 120  # o CSV tem ~500 KB; sem limite, um servidor travado penduraria o update-data


def coletar_fatores(url: str) -> pd.DataFrame:
    """Retornos diários dos fatores próprios em formato longo: ``data, fator, retorno``
    (mesmo formato e ordem do snapshot antigo, lido do banco)."""
    resposta = requests.get(url, timeout=TIMEOUT_S)
    resposta.raise_for_status()
    largo = pd.read_csv(io.StringIO(resposta.text))
    faltando = sorted(set(("data", *FATORES)) - set(largo.columns))
    if faltando:
        raise RuntimeError(f"CSV dos fatores sem as colunas {faltando} -- confira {url}")
    df = largo.melt(id_vars="data", value_vars=list(FATORES), var_name="fator", value_name="retorno")
    df["data"] = pd.to_datetime(df["data"])
    return df.sort_values(["data", "fator"], ignore_index=True)


@cronometro("extracao_fatores")
def extrair(data_exec: date | None = None) -> Path:
    """Extrai os fatores e salva em data/raw/fatores/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("fatores", "fatores", data_exec, base=config.DATA_RAW)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração dos fatores.", existente)
        return existente

    df = coletar_fatores(config.FATORES_URL)
    if df.empty:
        # salvar vazio envenenaria o cache do dia (o próximo run pularia a extração)
        raise RuntimeError(f"Endpoint respondeu, mas nenhum fator veio -- confira {config.FATORES_URL}.")
    real =utils.salvar_dataframe(df, destino)
    logger.info("Fatores salvos em %s (%d linhas, até %s).", real, len(df), df["data"].max().date())
    return real


if __name__ == "__main__":
    extrair()
