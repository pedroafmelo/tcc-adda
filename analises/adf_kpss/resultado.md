# Estacionariedade das entradas do SJM

Janela de treino do regime: 03/2010 a 12/2021 (142 meses).
ADF: H0 = raiz unitária; defasagens escolhidas por AIC até 12·(n/100)^(1/4) (padrão do statsmodels).
KPSS: H0 = estacionária em torno da mesma especificação; janela de Newey-West automática (Hobijn et al., 1998).
Estacionária = ADF rejeita (p < 0,05) e KPSS não rejeita (p > 0,05); inconclusiva = os testes discordam.
As 3 últimas variáveis aparecem também em nível, antes da variação mês a mês que entra no SJM.

| Variável | Forma | Especificação | ADF (p) | Defas. ADF | KPSS (p) | Defas. KPSS | Conclusão |
|---|---|---|---|---|---|---|---|
| vix | entrada do SJM | constante | < 0,001 | 0 | ≥ 0,10 | 7 | estacionária |
| ipca | entrada do SJM | constante | < 0,001 | 0 | ≥ 0,10 | 6 | estacionária |
| delta_cdi | entrada do SJM | constante | 0,505 | 11 | ≥ 0,10 | 7 | inconclusiva |
| retorno_usd_brl | entrada do SJM | constante | < 0,001 | 0 | ≥ 0,10 | 1 | estacionária |
| delta_trends_crise | entrada do SJM | constante | < 0,001 | 11 | ≥ 0,10 | 25 | estacionária |
| retorno_ibovespa | entrada do SJM | constante | < 0,001 | 1 | ≥ 0,10 | 8 | estacionária |
| vol_mercado | entrada do SJM | constante | < 0,001 | 0 | 0,097 | 4 | estacionária |
| wml | entrada do SJM | constante | < 0,001 | 0 | ≥ 0,10 | 2 | estacionária |
| cdi | nível (antes da variação) | constante | 0,045 | 13 | 0,010 | 8 | inconclusiva |
| cdi | nível (antes da variação) | constante + tendência | 0,231 | 13 | ≤ 0,01 | 8 | não estacionária |
| usd_brl_ptax | nível (antes da variação) | constante | 0,960 | 0 | ≤ 0,01 | 8 | não estacionária |
| usd_brl_ptax | nível (antes da variação) | constante + tendência | 0,324 | 0 | 0,066 | 8 | inconclusiva |
| trends_macro_crise | nível (antes da variação) | constante | 0,559 | 12 | ≤ 0,01 | 7 | não estacionária |
| trends_macro_crise | nível (antes da variação) | constante + tendência | 0,357 | 12 | ≥ 0,10 | 5 | inconclusiva |
