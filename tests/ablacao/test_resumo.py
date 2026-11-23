"""Testes do resumo das ablações (analises/ablacao/resumo.py)."""

from __future__ import annotations

import pytest

from analises.ablacao import resumo


def test_p_valor_empirico_conta_quem_empata_ou_supera_o_original():
    # 1 de 4 sementes >= original -> (1 + 1) / (4 + 1)
    assert resumo.p_valor_empirico([0.1, 0.2, 0.5, 0.3], original=0.5) == pytest.approx(2 / 5)
    # nenhuma supera: o menor p possível com 4 sementes é 1/5, nunca 0
    assert resumo.p_valor_empirico([0.1, 0.2], original=0.9) == pytest.approx(1 / 3)
