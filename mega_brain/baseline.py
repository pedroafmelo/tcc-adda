"""Baseline (config 1 de 4 da consolidação): features manuais clássicas,
sem passar pelo pipeline de geração via LLM -- serve de referência pra medir
o quanto a síntese de features (Structured/DSPy) agrega sobre fatores já
conhecidos da literatura. Cada função segue o mesmo contrato das candidatas
geradas (compute_feature(panel) -> pd.Series), pra passar pelo mesmo
validation.validar_candidata + scoring.pontuar_candidata."""

from __future__ import annotations

import numpy as np
import pandas as pd

def momentum_preco(panel: pd.DataFrame) -> pd.Series:
    """Momentum 12m-1m (Jegadeesh-Titman): retorno acumulado dos últimos 
    12 meses, excluindo o mais recente (evitando efeito de reversão de curto prazo)"""


    momentum_preco = (
        panel.assign(
            momentum_12_1 = lambda x: x.groupby(level="ativo", as_index=False)[
                "preco"
            ].transform(lambda y: y.shift(1)/y.shift(12) - 1)
        )
    )

    return momentum_preco["momentum_12_1"]


def value_earnings_yield(panel: pd.DataFrame) -> pd.Series:
    """Earnings yield: inverso do P/L. |EY| > 1 (P/L < 1 em módulo) vira NaN
    -- mesmo raciocínio do corte de outlier do DL/PL em painel.py: P/L perto
    de zero faz o inverso explodir, contaminando o z-score cross-sectional
    do mês inteiro."""

    earnings_yield = 1 / panel["p_l"]

    earnings_yield = earnings_yield.where(earnings_yield.abs() <= 1)

    return earnings_yield


def size_valor_mercado(panel: pd.DataFrame) -> pd.Series:
    """Size (efeito tamanho / small-cap premium): log do valor de mercado,
    invertido -- empresas menores tendem a ter retorno esperado maior, então
    o sinal precisa ser MAIOR pra empresas menores (`-log`, não `log` puro).
    `valor_mercado` nunca é zero ou negativo nos dados reais (é sempre o
    valor de mercado de uma empresa listada), então `log()` não corre risco
    de `-inf`/erro por log de zero -- não precisa do mesmo tratamento de
    outlier do value/ROE."""
    return -np.log(panel["valor_mercado"])


def qualidade_roe(panel: pd.DataFrame) -> pd.Series:
    """Qualidade: ROE (retorno sobre patrimônio líquido). |ROE| > 100 vira
    NaN -- mesmo raciocínio do corte de DL/PL e do earnings yield: ROE é
    lucro líquido dividido por patrimônio líquido, então patrimônio perto de
    zero faz a razão explodir (99% dos valores reais ficam abaixo de ~88;
    acima de 100 é artefato de patrimônio quase nulo, não sinal econômico)."""
    roe = panel["roe"]
    return roe.where(roe.abs() <= 100)


def variacao_atencao_ticker(panel: pd.DataFrame) -> pd.Series:
    """Variação percentual mensal do Google Trends do ticker -- a atenção "sem
    processamento", como referência para medir se a atenção crua já tem poder
    preditivo por si só, sem o que Structured/DSPy fazem em cima dela.

    Substitui (2026-11-21) o nível bruto do Trends, que dependia da normalização
    do Google pelo pico da janela da coleta (look-ahead): a variação relativa é
    imune a essa escala. Usa `trends_ticker` (busca pelo código, ex. "PETR4"): o
    sinal mais próximo de intenção de negociação de varejo. Metade das linhas
    tem Trends 0 (volume baixo demais): 0 -> 0 é variação nula; 0 -> positivo
    fica NaN (indefinido)."""
    atencao = panel["trends_ticker"]
    anterior = atencao.groupby(level="ativo").shift(1)
    variacao = atencao.groupby(level="ativo").pct_change(fill_method=None)
    return variacao.mask((atencao == 0) & (anterior == 0), 0.0).replace([np.inf, -np.inf], np.nan)
