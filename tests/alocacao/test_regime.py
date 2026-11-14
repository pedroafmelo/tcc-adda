"""Testes de alocacao/regime.py."""

from __future__ import annotations

from alocacao import regime


def test_fator_regime_e_neutro_em_mes_calmo():
    assert regime.fator_regime(0) == 1.0


def test_fator_regime_dobra_em_mes_de_estresse():
    assert regime.fator_regime(1) == regime.FATOR_REGIME_ESTRESSE
    assert regime.fator_regime(1) == 2.0
