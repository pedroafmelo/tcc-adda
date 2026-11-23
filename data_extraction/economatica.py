"""Snapshot dos exports da Economática em parquet.

Os CSVs exportados à mão da Economática (preço/volume, Ibovespa,
fundamentos, composição do índice, cadastro de ações) são o dataset congelado
do TCC. Esta conversão roda uma vez: guarda o texto bruto de cada célula
(``dtype=str``) para que os loaders de mega_brain/painel.py continuem fazendo
o mesmo parse de antes. O datafeed da Economática fica como caminho de
atualização futura, fora deste snapshot."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from data_extraction import config, utils
from relatorio.tempos import cronometro

logger = utils.setup_logging(__name__)

PASTA_ECONOMATICA = config.DATA_RAW / "economatica"

# Rodado uma vez em 2026-11-21; os CSVs de origem foram apagados depois da
# conversão (estão no histórico do git) -- o parquet é a fonte daqui pra frente.
ORIGENS = {
    "preco_volume": config.DATA_RAW / "preco_volume_fundamentos" / "preco_volume.csv",
    "ibovespa": config.DATA_RAW / "preco_volume_fundamentos" / "ibovespa.csv",
    "fundamentos": config.DATA_RAW / "preco_volume_fundamentos" / "fundamentos.csv",
    "composicao_ibov": config.DATA_RAW / "others" / "composicao_ibov.csv",
    "acoes_completo": config.DATA_RAW / "others" / "acoes_completo.csv",
}


@cronometro("extracao_economatica")
def converter_snapshots(origem: dict[str, Path], destino_dir: Path) -> list[Path]:
    """Converte cada CSV (latin1) em ``destino_dir/<nome>.parquet``, texto bruto preservado."""
    destino_dir.mkdir(parents=True, exist_ok=True)
    gravados = []
    for nome, caminho in origem.items():
        df = pd.read_csv(caminho, encoding="latin1", dtype=str)
        destino = destino_dir / f"{nome}.parquet"
        df.to_parquet(destino, index=False)
        logger.info("%s -> %s (%d linhas)", caminho.name, destino, len(df))
        gravados.append(destino)
    return gravados


if __name__ == "__main__":
    converter_snapshots(ORIGENS, PASTA_ECONOMATICA)
