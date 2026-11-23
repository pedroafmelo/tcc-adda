"""Extração do VIX (CBOE Volatility Index) via yfinance.

Propósito: o VIX é proxy de aversão a risco global. Mercados emergentes como o
Brasil tendem a ser sensíveis a picos do VIX, então ele entra como feature
complementar de REGIME (risk-on / risk-off) para o modelo."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from data_extraction import config, utils
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)


def coletar_vix(ticker: str = config.VIX_TICKER) -> pd.DataFrame:
    """Baixa o histórico diário do VIX desde o máximo disponível.

    Retorna colunas ``data, open, high, low, close``. Lida com o caso em que o
    yfinance devolve colunas MultiIndex (ticker no segundo nível).
    """
    bruto = yf.download(ticker, period="max", interval="1d", auto_adjust=False, progress=False)
    if isinstance(bruto.columns, pd.MultiIndex):
        bruto.columns = bruto.columns.get_level_values(0)
    df = bruto.reset_index()[["Date", "Open", "High", "Low", "Close"]]
    df.columns = ["data", "open", "high", "low", "close"]
    return df


@cronometro("extracao_vix")
def extrair(data_exec: date | None = None) -> Path:
    """Extrai o histórico do VIX e salva em data/raw/vix/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("vix", "vix", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração do VIX.", existente)
        return existente

    df = coletar_vix()
    real = utils.salvar_dataframe(df, destino)
    logger.info("VIX salvo em %s (%d pregões).", real, len(df))
    return real


if __name__ == "__main__":
    extrair()
