"""Modulação do Black-Litterman pelo regime de mercado (Etapa 4, SJM)."""

FATOR_REGIME_ESTRESSE = 2.0


def fator_regime(regime: int, g: float = FATOR_REGIME_ESTRESSE):
    """Multiplicador aplicado a delta e Omega: 1.0 se calmo (regime=0),
    `g` (padrão FATOR_REGIME_ESTRESSE) se estresse (regime=1)."""

    return g if regime == 1 else 1.0
