"""Mede o ruído entre coletas do Google Trends: recoleta alguns termos que já
estão no cache (mesma janela) e compara com o valor salvo.

O Google amostra as buscas, então a mesma consulta em dias diferentes não
devolve exatamente o mesmo índice 0–100. O número sai daqui para o parágrafo
de limitações do TCC. Não lê pelo caminho de cache do extrator nem grava nada
nele -- o snapshot do artigo fica intacto."""

from __future__ import annotations

import json
from typing import Callable

import pandas as pd

from data_extraction import config, trends, utils

logger = utils.setup_logging(__name__)

# 2 empresas grandes, 2 pequenas, 1 macro -- fixos para a medida ser reprodutível.
TERMOS = ["Petrobras", "Vale", "Alpargatas", "Ecorodovias", "crise"]
SAIDA = config.DATA_RAW / "trends" / "ruido_entre_coletas.json"


def medir_ruido(
    termos: list[str], provider, caminho_cache: Callable = trends._caminho_cache
) -> pd.DataFrame:
    """Uma linha por termo: correlação, diferença média absoluta (pontos do
    índice 0–100) e nº de meses em comum entre a coleta nova e o cache."""
    linhas = []
    for termo in termos:
        salvo = pd.read_parquet(caminho_cache(termo)).set_index("data")["valor"]
        novo = provider.coletar_lote([termo])[termo]
        comum = salvo.index.intersection(novo.index)
        a, b = salvo.loc[comum].astype(float), novo.loc[comum].astype(float)
        linhas.append(
            {
                "termo": termo,
                "correlacao": float(a.corr(b)),
                "dif_media_abs": float((a - b).abs().mean()),
                "n_meses": int(len(comum)),
            }
        )
    return pd.DataFrame(linhas)


if __name__ == "__main__":
    resultado = medir_ruido(TERMOS, trends.criar_provider())
    SAIDA.write_text(json.dumps(resultado.to_dict(orient="records"), ensure_ascii=False, indent=2))
    logger.info("Ruído entre coletas:\n%s", resultado.to_string(index=False))
