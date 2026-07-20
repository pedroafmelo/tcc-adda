# -*- coding: UTF-8 -*-
""" Contrato de interface da feature: assinatura que fixa que toda candidata gerada por
LLM dev seguir, normalização cross-sectional aplicada pelo harness, (nunca pela candidata) 
e validação de formato de saída."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
import pandas as pd

@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração
    
    ``code`` é o único campo executado (via exec); ``justificativa``nunca entra 
    na execução - existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy"]


def normalizar_cross_sectional(raw: pd.Series) -> pd.Series:
    """ 
    Normaliza a série da feature construída (sempre harness)

    Args: 
        raw[pd.Series]: A série criada pelo modelo a ser normalizada

    Returns:
        [pd.Series]: A série normalizada
    
    """

    def _z_score(grupo: pd.Series) -> pd.Series:
        desvio = grupo.std()
        if desvio == 0 or pd.isna(desvio):
            return pd.Series(float("nan"), index=grupo.index)
        return (grupo - grupo.mean()) / desvio
    
    return raw.groupby(level="data").transform(_z_score)