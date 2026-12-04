# IC das features: descoberta contra avaliação (v6)

IC médio das features de cada configuração (média simples entre as features do IC médio mensal).
Descoberta = 2019–2021 (o IC gravado na geração); avaliação = 2022–mai/2026. "No sinal da descoberta"
multiplica o IC de cada feature pelo sinal que ela teve na descoberta (feature de IC negativo também é
informativa; na média simples, inversões em sentidos opostos se cancelam). Por feature: `resultado.csv`.

| Configuração | Features | IC descoberta | IC avaliação | IC descoberta, no sinal da descoberta | IC avaliação, no sinal da descoberta | Mantém o sinal |
|---|---|---|---|---|---|---|
| Baseline | 5 | +0,015 | +0,025 | +0,026 | +0,017 | 3 de 5 |
| Structured | 10 | +0,029 | +0,003 | +0,029 | +0,003 | 5 de 10 |
| DSPy | 10 | +0,022 | +0,002 | +0,027 | +0,002 | 6 de 10 |
| Combined | 20 | +0,026 | +0,002 | +0,028 | +0,002 | 11 de 20 |

## Sharpe

Sharpe anualizado da carteira dólar-neutra das candidatas (`mega_brain.scoring.calcular_sharpe_carteira`:
peso = z-score da feature / Σ|z| no mês, sobre o alvo = retorno excedente ao Ibovespa no mês seguinte; não é
excesso ao CDI). É o Sharpe da nota de seleção (IC + Sharpe); a descoberta bate com o gravado no manifest.
"No sinal da descoberta" usa o sinal do Sharpe de cada feature na descoberta.

| Configuração | Features | Sharpe descoberta | Sharpe avaliação | Sharpe descoberta, no sinal da descoberta | Sharpe avaliação, no sinal da descoberta | Mantém o sinal |
|---|---|---|---|---|---|---|
| Baseline | 5 | -0,19 | +0,35 | +0,75 | -0,50 | 1 de 5 |
| Structured | 10 | +0,68 | +0,13 | +0,68 | +0,13 | 4 de 10 |
| DSPy | 10 | +0,83 | +0,17 | +0,83 | +0,17 | 9 de 10 |
| Combined | 20 | +0,75 | +0,15 | +0,75 | +0,15 | 13 de 20 |
