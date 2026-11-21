from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ScoreCandidata:
    ic_medio: float
    sharpe: float


def calcular_ic_mensal(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series,
        minimo_ativos: int = 5
) -> pd.Series:
    """IC de Spearman mês a mês (feature vs. retorno excedente do mês
    seguinte) -- série completa, NaN nos meses com menos de `minimo_ativos`
    ativos válidos. Usada tanto pra tirar a média (calcular_ic_spearman)
    quanto pra medir estabilidade do IC ao longo do tempo (Etapa 3)."""

    def _ic_do_mes(feature_mes: pd.Series) -> float:
        retorno_mes = retorno_futuro.loc[feature_mes.index]
        validos = feature_mes.notna() & retorno_mes.notna()
        if validos.sum() < minimo_ativos:
            return np.nan

        return feature_mes[validos].corr(retorno_mes[validos], method="spearman")

    return feature_normalizada.groupby(level="data").apply(_ic_do_mes)


def calcular_ic_spearman(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series,
        minimo_ativos: int = 5
) -> float:
    """IC de Spearman médio sobre os meses com pelo menos `minimo_ativos`
    ativos válidos."""
    return calcular_ic_mensal(feature_normalizada, retorno_futuro, minimo_ativos).mean()


def calcular_sharpe_carteira(
        feature_normalizada: pd.Series,
        retorno_futuro: pd.Series
) -> float:
    """Sharpe anualizado de uma carteira dólar-neutra hipotética, com peso
    de cada ativo = z-score da feature (normalidzado por data para soma 
    dos pesos = 1). Só entram linhas com feature E alvo: um não-membro (alvo
    NaN) não pode diluir os pesos dos membros."""
    validos = feature_normalizada.notna() & retorno_futuro.reindex(feature_normalizada.index).notna()
    feature_normalizada = feature_normalizada[validos]
    if feature_normalizada.empty:
        return np.nan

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