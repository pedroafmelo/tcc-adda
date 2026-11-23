# Defasagens de divulgação no painel

Convenção: a linha do mês M do painel usa o preço de fechamento de M e só informação
publicada até o fechamento de M; o alvo é o retorno de M para M+1. Regras em
`mega_brain/painel.py`.

| Dado | Frequência na fonte | Regra no painel | Por quê |
|---|---|---|---|
| IPCA, IGP-M | mensal | valor de referência M entra na linha M+1 | IBGE/FGV divulgam ~10–15 dias após o fim de M |
| Fundamentos (P/L, P/VPA, ROE, margem, DL/PL, receita, valor de mercado) | trimestral | último balanço com divulgação até o dia 1 do mês (merge_asof "para trás") | só usa balanço já público; balanço divulgado no meio do mês entra no mês seguinte (conservador) |
| Data de divulgação ausente ou implausível (> 200 dias) | — | fim do trimestre + 90 dias | contingência; prazo legal de divulgação do ITR é 45 dias e do anual, 90 |
| CDI, Selic diária | diária | acumulada dentro de M | conhecida no fechamento de M |
| Selic meta, PTAX | diária | último valor de M | conhecida no fechamento de M |
| VIX | diária | último fechamento de M | conhecido no fechamento de M |
| Google Trends | mensal | valor de M na linha M | série mensal fecha junto com o mês (ver limitação da escala) |
| Composição do Ibovespa | quadrimestral (carteira teórica) | peso vigente em M | carteira divulgada antes da vigência |
| Fatores de risco próprios | diária | agregados dentro de M | conhecidos no fechamento de M |
| Retorno do Ibovespa no regime | mensal | retorno realizado de M−1 para M | evita usar o retorno futuro no SJM |

## Divulgação real dos balanços (universo de 168 ações)

- Balanços: 9153; com data de divulgação válida: 7897 (86,3%); pela contingência de 90 dias: 1256 (13,7%).
- Defasagem entre o fim do trimestre e a divulgação: mediana de 41 dias, percentil 90 de 77 dias, máximo de 199 dias.
