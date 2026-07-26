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


def atencao_bruta_trends(panel: pd.DataFrame) -> pd.Series:
    """Atenção bruta do Google Trends, sem nenhuma transformação -- serve de
    referência pra medir se a atenção crua já tem poder preditivo por si só,
    sem o processamento que Structured/DSPy fazem.

    Usa `trends_ticker` (busca pelo código de negociação, ex. "PETR4"), não
    `trends_empresa` (busca pelo nome, ex. "Petrobras"): segundo o glossário
    econômico, quem busca o ticker literal já sabe que é uma ação e está
    checando cotação/home broker -- é o sinal mais próximo de intenção de
    negociação de varejo, o candidato mais direto pra hipótese central do
    projeto. `trends_empresa` é mais ruidoso (captura gente só lendo notícia,
    não necessariamente negociando)."""
    return panel["trends_ticker"]