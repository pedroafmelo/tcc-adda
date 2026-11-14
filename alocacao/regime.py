"""Modulação do Black-Litterman pelo regime de mercado (Etapa 4, SJM)."""

FATOR_REGIME_ESTRESSE = 2.0


def fator_regime(regime: int):
    """Multiplicador aplicado a delta e Omega: 1.0 se calmo (regime=0),
    FATOR_REGIME_ESTRESSE se estresse (regime=1)."""

    return FATOR_REGIME_ESTRESSE if regime == 1 else 1.0