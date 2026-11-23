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
from relatorio.tempos import cronometro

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


# Tickers que saíram do índice antes de 2015 (entraram no universo para evitar
# viés de sobrevivência): nome buscável e/ou setor quando o cadastro da
# Economática vem abreviado ou com setor "-". None = mantém o que veio.
# Setor copiado de um par já no universo (ex.: Telemar -> setor da Oi).
OVERRIDES_TICKER: dict[str, tuple[str | None, str | None]] = {
    "AGEI3": ("Agre Empreendimentos", "construção civil"),
    "AEDU3": ("Anhanguera Educacional", "diversos"),
    "BISA3": ("Brookfield Incorporações", "construção civil"),
    "RLOG3": ("Cosan Logística", None),
    "MMXM3": ("MMX", None),
    "NETC4": ("Net Serviços", "telecomunicações"),
    "OGXP3": ("OGX", None),
    "PRTX3": (None, "transporte"),
    "RDCD3": (None, "serviços financeiros diversos"),
    "RSID3": ("Rossi Residencial", None),
    "TAMM4": ("TAM Linhas Aéreas", "transporte"),
    "TNLP3": ("Oi ação", "telecomunicações"),
    "TNLP4": ("Oi ação", "telecomunicações"),
    "TMAR5": ("Oi ação", "telecomunicações"),
    "LAND3": ("Terra Santa Agro", None),
    "VIVO4": (None, "telecomunicações"),
}


def aplicar_overrides_ticker(linha: dict) -> dict:
    """Aplica OVERRIDES_TICKER a uma linha do universo (ticker, empresa, termo_setorial)."""
    empresa, setor = OVERRIDES_TICKER.get(linha["ticker"], (None, None))
    return {**linha, "empresa": empresa or linha["empresa"], "termo_setorial": setor or linha["termo_setorial"]}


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


_MESES = {"Jan": 1, "Fev": 2, "Mar": 3, "Abr": 4, "Mai": 5, "Jun": 6,
          "Jul": 7, "Ago": 8, "Set": 9, "Out": 10, "Nov": 11, "Dez": 12}
COLUNA_PESO = "Comp carteira|em %|Ibovespa"


@cronometro("universo")
def gerar_universo(composicao: Path, acoes: Path, destino: Path, inicio: str = "2010-01-01") -> pd.DataFrame:
    """Universo = todo ativo com peso no Ibovespa em algum mês >= ``inicio``
    (composição ponto-no-tempo da Economática), com nome e setor do cadastro
    de ações. Inclui quem saiu do índice cedo -- tirar esses seria viés de
    sobrevivência no treino."""
    comp = pd.read_parquet(composicao)
    partes = comp["Data"].str.split("-", n=1, expand=True)
    mes, ano = partes[0], partes[1]
    data = pd.to_datetime(dict(year=ano.astype(int), month=mes.map(_MESES), day=1))
    peso = comp[COLUNA_PESO]
    membro = peso.notna() & (peso.str.strip() != "-") & (data >= pd.Timestamp(inicio))
    tickers = {limpar_ticker(a) for a in comp.loc[membro, "Ativo"]}

    cadastro = pd.read_parquet(acoes)
    linhas: list[dict] = []
    vistos: set[str] = set()
    for _, r in cadastro.iterrows():
        ticker = limpar_ticker(str(r["Ativo"]))
        if ticker not in tickers or ticker in vistos:
            continue
        vistos.add(ticker)
        linhas.append(
            aplicar_overrides_ticker(
                {
                    "ticker": ticker,
                    "empresa": limpar_nome(str(r["Nome"])),
                    "termo_setorial": termo_setor(
                        str(r["Subsetor Bovespa"]), str(r.get("Setor Econômico|Bovespa", ""))
                    ),
                }
            )
        )
    faltando = tickers - vistos
    if faltando:
        logger.warning("Membros sem cadastro em acoes_completo (fora do universo): %s", sorted(faltando))
    saida = pd.DataFrame(linhas, columns=["ticker", "empresa", "termo_setorial"])
    destino.parent.mkdir(parents=True, exist_ok=True)
    saida.to_csv(destino, index=False, encoding="utf-8")
    return saida


if __name__ == "__main__":
    pasta = config.DATA_RAW / "economatica"
    saida = gerar_universo(pasta / "composicao_ibov.parquet", pasta / "acoes_completo.parquet", config.UNIVERSO_CSV)
    logger.info("Universo gerado: %d ativos -> %s", len(saida), config.UNIVERSO_CSV)
