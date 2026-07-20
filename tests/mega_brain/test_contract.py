"""Testes do contrato de interface da feature (mega_brain/contract.py)."""

from __future__ import annotations

import dataclasses

import pytest

from mega_brain import contract


def test_candidate_metadata_guarda_campos_e_e_imutavel():
    meta = contract.CandidateMetadata(
        code="def compute_feature(panel):\n    return panel['preco']",
        justificativa="Momentum de preço de curto prazo.",
        rota="structured",
    )
    assert meta.code.startswith("def compute_feature")
    assert meta.justificativa == "Momentum de preço de curto prazo."
    assert meta.rota == "structured"

    with pytest.raises(dataclasses.FrozenInstanceError):
        meta.rota = "dspy"
