"""Gera o CSV do universo (data_extraction/universo_ibovespa.csv) a partir do
dataset bruto de ativos que já passaram pelo Ibovespa (data/raw/others/).

Saída no formato que ``config.carregar_universo`` lê: ``ticker,empresa,termo_setorial``.
- ticker: sem o sufixo de bolsa (``ALOS3<XBSP>`` -> ``ALOS3``).
- empresa: nome "buscável" — remove sufixos corporativos (S/A, ON, PN, Part…) e
  aplica overrides para abreviações ruins de busca (Economática).
- termo_setorial: Subsetor Bovespa em minúsculas (fallback p/ Setor Econômico).

Uma linha por ticker (classes duplicadas ficam; a dedup de NOME/SETOR para as
requisições acontece em ``trends.construir_keywords``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from data_extraction import config, utils

logger = utils.setup_logging(__name__)

# Sufixos corporativos removidos do fim do nome (repetidamente).
_SUFIXOS = re.compile(
    r"\s+(S/?A|S\.A\.?|ON|PN[ABC]?|UNT|Part\.?|Participaç(?:ões|oes)|Holding)\.?$",
    re.IGNORECASE,
)

# Abreviações Economática -> termo de busca coloquial (alta confiança apenas).
OVERRIDES_NOME: dict[str, str] = {
    "P.Acucar-Cbd": "Pão de Açúcar",
    "Sid Nacional": "Siderúrgica Nacional",
    "Cyrela Realt": "Cyrela",
    "BR Malls Par": "BR Malls",
    "BR Propert": "BR Properties",
    "Carrefour BR": "Carrefour",
    "Cia Hering": "Hering",
    "Energias BR": "Energias do Brasil",
    "Getnet BR": "Getnet",
    "Log Com Prop": "LOG Commercial Properties",
    "Rumo Log": "Rumo",
    # nomes ambíguos: "ação" desambigua para a empresa/ação (não "oi"/"gol" comuns)
    "Oi": "Oi ação",
    "Gol": "Gol ação",
}


def limpar_ticker(ativo: str) -> str:
    """Remove o sufixo de bolsa entre <>: ``ALOS3<XBSP>`` -> ``ALOS3``."""
    return re.sub(r"<[^>]*>", "", ativo).strip()


def limpar_nome(nome: str) -> str:
    """Normaliza o nome da empresa para um termo de busca do Google Trends."""
    nome = nome.strip()
    if nome in OVERRIDES_NOME:
        return OVERRIDES_NOME[nome]
    anterior = None
    while anterior != nome:  # "Rumo S.A." -> "Rumo"; remove sufixos encadeados
        anterior = nome
        nome = _SUFIXOS.sub("", nome).strip()
    return nome


def termo_setor(subsetor: str, setor_economico: str) -> str:
    """Subsetor Bovespa em minúsculas; se ausente ('-'), usa o setor econômico.

    Retorna "" quando ambos estão ausentes ('-'/vazio) — o construir_keywords
    ignora termos vazios, evitando queries inválidas (ex.: '-' dá 400 no SerpApi).
    """
    sub = (subsetor or "").strip()
    if sub and sub != "-":
        return sub.lower()
    eco = (setor_economico or "").strip()
    return eco.lower() if eco and eco != "-" else ""


def gerar_universo(origem: Path, destino: Path) -> pd.DataFrame:
    """Lê o dataset bruto e escreve o CSV do universo (1 linha por ticker)."""
    df = pd.read_csv(origem)
    linhas: list[dict] = []
    vistos: set[str] = set()
    for _, r in df.iterrows():
        ticker = limpar_ticker(str(r["Ativo"]))
        if not ticker or ticker in vistos:
            continue
        vistos.add(ticker)
        linhas.append(
            {
                "ticker": ticker,
                "empresa": limpar_nome(str(r["Nome"])),
                "termo_setorial": termo_setor(
                    str(r["Subsetor Bovespa"]), str(r.get("Setor Econômico|Bovespa", ""))
                ),
            }
        )
    saida = pd.DataFrame(linhas, columns=["ticker", "empresa", "termo_setorial"])
    destino.parent.mkdir(parents=True, exist_ok=True)
    saida.to_csv(destino, index=False, encoding="utf-8")
    return saida


if __name__ == "__main__":
    origem = config.DATA_RAW / "others" / "ativos_ibov.csv"
    saida = gerar_universo(origem, config.UNIVERSO_CSV)
    logger.info("Universo gerado: %d ativos -> %s", len(saida), config.UNIVERSO_CSV)
