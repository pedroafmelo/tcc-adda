# Auditoria: dependência do nível do SVI (Google Trends)

Feature invariante = valor normalizado inalterado quando cada termo do Trends é multiplicado por uma
constante arbitrária (3 reescalas; correlação de Spearman mínima ≥ 0.9999).

**5 de 25 features dependem do nível do SVI.**

| id | rota | usa Trends | correlação mínima | invariante | justificativa |
|---|---|---|---|---|---|
| 4 | baseline | sim | 0,8597 | **não** | Atenção bruta do Google Trends (busca pelo ticker), sem nenhum processamento -- referência pra medir se a aten |
| 106 | dspy | sim | 0,9966 | **não** | Quando a atenção de busca setorial (contágio setorial) acelera muito mais rápido do que o volume financeiro ef |
| 18 | structured | sim | 0,9776 | **não** | Um crescimento real de receita que ainda não gerou aumento correspondente na busca pelo nome da empresa (atenç |
| 26 | structured | sim | 0,9684 | **não** | A variação de 3 meses em trends_ticker captura intenção de negociação (checagem de cotação/home broker), mas o |
| 86 | structured | sim | 0,9767 | **não** | Um choque de atenção setorial (contágio amplo, macro-wide dentro do setor, não idiossincrático de um ativo) de |
| 0 | baseline | não | 1,0000 | sim | Momentum de preço 12m-1m (Jegadeesh-Titman): ações que subiram mais nos últimos 12 meses (excluindo o mês mais |
| 1 | baseline | não | 1,0000 | sim | Value (earnings yield = 1/P_L): ações mais baratas em relação ao lucro que geram tendem a ter retorno esperado |
| 2 | baseline | não | 1,0000 | sim | Size: empresas menores tendem a ter retorno esperado maior que empresas grandes (small-cap premium). |
| 3 | baseline | não | 1,0000 | sim | Qualidade (ROE): empresas mais rentáveis sobre o patrimônio líquido tendem a superar empresas menos rentáveis. |
| 35 | dspy | sim | 1,0000 | sim | Quando o crescimento da atenção por notícia/evento (`trends_empresa`) supera o crescimento do volume financeir |
| 41 | dspy | sim | 1,0000 | sim | Um pico de atenção de busca por "inflação" acima do padrão histórico funciona como sinal de regime de ansiedad |
| 44 | dspy | sim | 1,0000 | sim | Crescimento de receita líquida acompanhado por um pico anormal de atenção de busca por notícia/evento (`trends |
| 45 | dspy | sim | 1,0000 | sim | Quando a busca idiossincrática pelo ticker (intenção de negociar, não contágio setorial) sobe acima do seu pró |
| 50 | dspy | não | 1,0000 | sim | Crescimento real de receita (deflacionado pela inflação acumulada em 12 meses) combinado com earnings yield el |
| 55 | dspy | não | 1,0000 | sim | Quando a receita líquida cresce mais rápido do que a capitalização de mercado em uma janela de 12 meses, a emp |
| 59 | dspy | não | 1,0000 | sim | Crescimento de receita líquida acompanhado de expansão simultânea de margem líquida sinaliza alavancagem opera |
| 64 | dspy | sim | 1,0000 | sim | Quando a atenção de busca por "crise"/"recessão" dispara acima do próprio padrão histórico — sinal de regime d |
| 116 | dspy | sim | 1,0000 | sim | Um choque anormal de atenção de varejo a "dólar" funciona como sinal de regime cambial, e cruzá-lo com a sensi |
| 12 | structured | sim | 1,0000 | sim | Um choque de atenção setorial (variação de trends_setor) reflete contágio de busca que não diferencia ativos d |
| 34 | structured | sim | 1,0000 | sim | Mede a duração (em meses consecutivos) em que a intenção de negociação via checagem de cotação/home broker (tr |
| 71 | structured | sim | 1,0000 | sim | Interage a surpresa de atenção própria do ticker (z-score temporal de trends_ticker) com o regime de aversão a |
| 73 | structured | sim | 1,0000 | sim | Captura a hipótese de difusão lenta de informação (Hong & Stein): uma surpresa de atenção de intenção de negoc |
| 75 | structured | sim | 1,0000 | sim | Interage a surpresa de atenção de intenção de negociar (z-score temporal de trends_ticker) com o crescimento r |
| 78 | structured | sim | 1,0000 | sim | Quando a atenção macro ao dólar (trends_macro_dolar) dispara acima do seu próprio histórico — um sinal de regi |
| 85 | structured | não | 1,0000 | sim | Um choque positivo na taxa de juros real (nivel nominal de politica monetaria mensalizado menos inflacao corre |
