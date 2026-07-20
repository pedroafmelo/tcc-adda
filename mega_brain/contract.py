# -*- coding: UTF-8 -*-
""" Contrato de interface da feature: assinatura que fixa que toda candidata gerada por
LLM dev seguir, normalização cross-sectional aplicada pelo harness, (nunca pela candidata) 
e validação de formato de saída."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class CandidateMetadata:
    """Metadata de uma candidata a feature, produzida por uma das rotas de geração
    
    ``code`` é o único campo executado (via exec); ``justificativa``nunca entra 
    na execução - existe só para o metadata salvo em candidates/.
    """

    code: str
    justificativa: str
    rota: Literal["structured", "dspy"]
