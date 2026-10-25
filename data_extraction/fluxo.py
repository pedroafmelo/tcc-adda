"""Extração do fluxo de investidores na B3 via API dadosdemercado.com.br.

ENDPOINT (validado na doc oficial em 2026-07-05, mas REVALIDAR MANUALMENTE):

    GET https://api.dadosdemercado.com.br/v1/investors
    Header: Authorization: Bearer {token}

Não recebe parâmetros: retorna o histórico completo (wide, um registro por data
com 7 categorias). O path fica centralizado em config.DADOSDEMERCADO_INVESTORS_PATH
para troca trivial. Alternativa documentada: "/bolsa/investidores-estrangeiros".
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import requests

from data_extraction import config, utils

logger = utils.setup_logging(__name__)


@utils.retry_com_backoff((utils.ErroRateLimit,), logger=logger)
def buscar_investidores(
    token: str,
    base_url: str = config.DADOSDEMERCADO_BASE_URL,
    path: str = config.DADOSDEMERCADO_INVESTORS_PATH,
) -> list[dict]:
    """Chama GET {base_url}{path} com Bearer token e retorna a lista de registros.

    Levanta ErroAutenticacao em 401/403 e ErroRateLimit em 429 (com retry).
    """
    url = f"{base_url}{path}"
    resp = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    if resp.status_code in (401, 403):
        raise utils.ErroAutenticacao(
            "Autenticação falhou (%d). Configure DADOSDEMERCADO_API_TOKEN no .env "
            "(solicite acesso em api@dadosdemercado.com.br)." % resp.status_code
        )
    if resp.status_code == 429:
        raise utils.ErroRateLimit("429 rate limit no endpoint de investidores.")
    resp.raise_for_status()
    return resp.json()


def investidores_para_longo(
    registros: list[dict], field_map: dict[str, str] = config.INVESTOR_FIELD_MAP
) -> pd.DataFrame:
    """Converte os registros wide da API em formato longo por categoria.

    Schema: categoria_investidor | data | saldo_financeiro | tipo_mercado.
    tipo_mercado fica nulo (endpoint não tem quebra por tipo de mercado).
    """
    linhas: list[dict] = []
    for reg in registros:
        for campo, categoria in field_map.items():
            linhas.append(
                {
                    "categoria_investidor": categoria,
                    "data": reg.get("date"),
                    "saldo_financeiro": reg.get(campo),
                    "tipo_mercado": None,
                }
            )
    df = pd.DataFrame(
        linhas, columns=["categoria_investidor", "data", "saldo_financeiro", "tipo_mercado"]
    )
    df["data"] = pd.to_datetime(df["data"])
    return df


def extrair(data_exec: date | None = None) -> Path:
    """Extrai o fluxo de investidores e salva em data/raw/fluxo/. Idempotente."""
    data_exec = data_exec or date.today()
    destino = utils.caminho_saida("fluxo", "fluxo_investidores", data_exec)
    existente = utils.saida_existe(destino)
    if existente is not None:
        logger.info("Saída já existe (%s); pulando extração do fluxo.", existente)
        return existente

    token = config.DADOSDEMERCADO_TOKEN
    if not token:
        raise utils.ErroAutenticacao(
            "DADOSDEMERCADO_API_TOKEN ausente. Copie .env.example para .env e "
            "preencha o token (solicite em api@dadosdemercado.com.br)."
        )

    registros = buscar_investidores(token)
    df = investidores_para_longo(registros)
    # filtro client-side pelo início configurado (endpoint retorna tudo)
    df = df[df["data"] >= pd.Timestamp(config.DATA_INICIO)]
    real = utils.salvar_dataframe(df, destino)
    logger.info("Fluxo salvo em %s (%d linhas).", real, len(df))
    return real


if __name__ == "__main__":
    extrair()
