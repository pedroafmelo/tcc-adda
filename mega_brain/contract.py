# -*- coding: UTF-8 -*-
""" Contrato de interface da feature: assinatura que fixa que toda candidata gerada por
LLM dev seguir, normalização cross-sectional aplicada pelo harness, (nunca pela candidata) 
e validação de formato de saída."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal
import pandas as pd

@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração
    
    ``code`` é o único campo executado (via exec); ``justificativa``nunca entra 
    na execução - existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy", "baseline"]


def elegibilidade(panel: pd.DataFrame) -> pd.Series:
    """Linha (ativo, mês) elegível = o ativo era membro do Ibovespa naquele
    mês (peso não nulo na composição ponto-no-tempo)."""
    return panel["peso_ibov"].notna()


def normalizar_cross_sectional(raw: pd.Series, elegivel: pd.Series | None = None) -> pd.Series:
    """Z-score cross-sectional mês a mês (sempre harness).

    Média e desvio de cada mês vêm só das linhas `elegivel` (membros do
    índice naquele mês; None = todas), e a régua é aplicada a TODAS as linhas
    com dado: o não-membro fica com valor (histórico das sequências do
    LSTM/GRU) mas nunca influencia a régua. Mês com desvio 0 ou indefinido
    vira NaN inteiro."""
    base = raw if elegivel is None else raw.where(elegivel.reindex(raw.index, fill_value=False))
    media = base.groupby(level="data").transform("mean")
    desvio = base.groupby(level="data").transform("std")
    return (raw - media) / desvio.where(desvio != 0)


def validar_formato_saida(resultado: pd.Series, panel: pd.DataFrame) -> bool:
    """
    Valida que o retorno de compute_feature respeita o contrato de saída

    Deve rodar antes de normalizar_cross_sectional - nunca normalizar um
    retorno que ainda não passou por esta validação.
    """
    if not isinstance(resultado, pd.Series):
        raise ValueError(
            "compute_feature deve retornar pd.Series, retornou "
            f"{type(resultado).__name__}"
        )
    
    if not resultado.index.equals(panel.index):
        faltando = panel.index.difference(resultado.index)
        sobrando = resultado.index.difference(panel.index)
        raise ValueError(
            "índice do retorno de compute_feature não bate com panel.index "
            f"(faltando={len(faltando)}), linha(s), sobrando={len(sobrando)} linha(s)"
        )