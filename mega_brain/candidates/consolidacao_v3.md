# Consolidação v3 — Top-10 por rota (pool unido das 2 rodadas)

Gerado por `python -m mega_brain.consolidacao`. Pontuação só na janela de descoberta
(2019–2021), só membros do índice, alvo = excesso sobre o Ibovespa. Nenhum número de 2022+.

## Structured

| id | rodada | IC médio | Sharpe | justificativa |
|---|---|---|---|---|
| 78 | 2 | +0.0527 | +1.207 | Quando a atenção macro ao dólar (trends_macro_dolar) dispara acima do seu próprio históric |
| 75 | 2 | +0.0204 | +1.054 | Interage a surpresa de atenção de intenção de negociar (z-score temporal de trends_ticker) |
| 85 | 2 | +0.0325 | +1.018 | Um choque positivo na taxa de juros real (nivel nominal de politica monetaria mensalizado  |
| 34 | 1 | +0.0100 | +0.823 | Mede a duração (em meses consecutivos) em que a intenção de negociação via checagem de cot |
| 71 | 2 | +0.0284 | +0.676 | Interage a surpresa de atenção própria do ticker (z-score temporal de trends_ticker) com o |
| 86 | 2 | +0.0196 | +0.661 | Um choque de atenção setorial (contágio amplo, macro-wide dentro do setor, não idiossincrá |
| 18 | 1 | +0.0171 | +0.534 | Um crescimento real de receita que ainda não gerou aumento correspondente na busca pelo no |
| 12 | 1 | +0.0444 | +0.498 | Um choque de atenção setorial (variação de trends_setor) reflete contágio de busca que não |
| 73 | 2 | +0.0148 | +0.468 | Captura a hipótese de difusão lenta de informação (Hong & Stein): uma surpresa de atenção  |
| 26 | 1 | +0.0233 | +0.431 | A variação de 3 meses em trends_ticker captura intenção de negociação (checagem de cotação |

Origem do Top-10 final por rodada: {2: 6, 1: 4}.
Top-10 que a rodada 1 teria sozinha: IC médio +0.0165, Sharpe médio +0.316.
Top-10 que a rodada 2 teria sozinha: IC médio +0.0281, Sharpe médio +0.635.
Similaridade entre os Top-10 das rodadas (média da maior |correlação|): 0.25.

## Dspy

| id | rodada | IC médio | Sharpe | justificativa |
|---|---|---|---|---|
| 41 | 1 | +0.0543 | +1.598 | Um pico de atenção de busca por "inflação" acima do padrão histórico funciona como sinal d |
| 64 | 1 | +0.0760 | +1.064 | Quando a atenção de busca por "crise"/"recessão" dispara acima do próprio padrão histórico |
| 59 | 1 | +0.0162 | +0.985 | Crescimento de receita líquida acompanhado de expansão simultânea de margem líquida sinali |
| 55 | 1 | +0.0228 | +0.922 | Quando a receita líquida cresce mais rápido do que a capitalização de mercado em uma janel |
| 106 | 2 | +0.0080 | +0.927 | Quando a atenção de busca setorial (contágio setorial) acelera muito mais rápido do que o  |
| 45 | 1 | -0.0131 | +0.785 | Quando a busca idiossincrática pelo ticker (intenção de negociar, não contágio setorial) s |
| 35 | 1 | +0.0100 | +0.645 | Quando o crescimento da atenção por notícia/evento (`trends_empresa`) supera o crescimento |
| 50 | 1 | +0.0179 | +0.589 | Crescimento real de receita (deflacionado pela inflação acumulada em 12 meses) combinado c |
| 44 | 1 | -0.0118 | +0.610 | Crescimento de receita líquida acompanhado por um pico anormal de atenção de busca por not |
| 116 | 2 | +0.0212 | +0.568 | Um choque anormal de atenção de varejo a "dólar" funciona como sinal de regime cambial, e  |

Origem do Top-10 final por rodada: {1: 8, 2: 2}.
Top-10 que a rodada 1 teria sozinha: IC médio +0.0230, Sharpe médio +0.819.
Top-10 que a rodada 2 teria sozinha: IC médio +0.0132, Sharpe médio +0.381.
Similaridade entre os Top-10 das rodadas (média da maior |correlação|): 0.10.
