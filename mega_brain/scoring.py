from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ScoreCandidata:
    ic_medio: float
    sharpe: float


def calcular_ic_spearman(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series,
        minimo_ativos: int = 5
) -> float:
    """IC de Spearman mensal (feature vs. retorno excedente do mês seguinte).
    média sobre os meses com pelo menos `minimo_ativos` ativos válidos."""

    def _ic_do_mes(feature_mes: pd.Series) -> float:
        retorno_mes = retorno_futuro.loc[feature_mes.index]
        validos = feature_mes.notna() & retorno_mes.notna()
        if validos.sum() < minimo_ativos:
            return np.nan
        
        return feature_mes[validos].corr(retorno_mes[validos], method="spearman")
    
    ic_mensal = feature_normalizada.groupby(level="data").apply(_ic_do_mes)
    return ic_mensal.mean()


def calcular_sharpe_carteira(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series
) -> float:
    """Sharpe anualizado de uma carteira dólar-neutra hipotética, com peso
    de cada ativo = z-score da feature (normalidzado por data para soma 
    dos pesos = 1)."""

    def _peso(feature_mes: pd.Series) -> pd.Series:
        exposicao_bruta = feature_mes.abs().sum()
        if exposicao_bruta == 0:
            return pd.Series(np.nan, index=feature_mes.index)
        
        return feature_mes / exposicao_bruta
    
    peso = feature_normalizada.groupby(level="data").transform(_peso)
    retorno_portfolio = (peso * retorno_futuro).groupby(level="data").sum(min_count=1)

    return retorno_portfolio.mean() / retorno_portfolio.std() * np.sqrt(12)


def pontuar_candidata(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series,
        minimo_ativos: int = 5
) -> ScoreCandidata:
    """Amarra as duas métricas - é isso que o pipeline de aceitação e o 
    mIPRO (mais adiante) vão consumir"""

    ic_medio = calcular_ic_spearman(feature_normalizada, 
                                    retorno_futuro, 
                                    minimo_ativos)
    sharpe = calcular_sharpe_carteira(feature_normalizada, retorno_futuro)

    return ScoreCandidata(ic_medio, sharpe)