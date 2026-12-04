# Insumos complementares para o texto do TCC (v6)

Gerado em 23/11/2026, na branch `feature/insumos-complemento`. Nada muda na configuração oficial
(v6): tudo sai de scripts em `analises/`, com as figuras no estilo de `relatorio/estilo_tcc.py`
(PDF + PNG). Cada número traz o arquivo de origem. Os scripts rodam da raiz com
`uv run python -m analises.<pasta>.rodar`.

Convenções que valem para tudo abaixo:

- **Janela de avaliação:** meses de formação de jan/2022 a mai/2026 (53 carteiras). O retorno
  realizado vai de fev/2022 a jun/2026, porque a carteira formada no fim do mês t rende em t + 1.
  O subperíodo 2025–26 é formado de jan/2025 a mai/2026.
- **Retorno anualizado:** taxa composta, (1 + acumulado)^(12/meses) − 1. É a taxa fixa por ano que
  leva ao mesmo acumulado. O JSON oficial traz outra medida, (1 + média mensal)^12 − 1, que fica
  acima por causa da volatilidade e não bate com o acumulado. Exemplo da Baseline com regime:
  12,0% contra 13,5%; a diferença (≈ σ²/2) é o custo da oscilação.
- **Bruto e líquido:** o custo é de 20 bps por perna, ou seja, 2 × giro × 0,20% ao mês. Nas tabelas
  novas, volatilidade e drawdown são calculados sobre o **líquido**, coerentes com o acumulado e o
  Sharpe líquidos. O JSON oficial e a T4 antiga usam o drawdown bruto, uma convenção registrada no
  código (`alocacao/backtest.py`, `sharpe_carteira`).
  - A volatilidade praticamente não muda (o custo é quase constante de um mês para outro).
  - O drawdown líquido fica de 0,0 a 1,7 p.p. mais fundo. As duas colunas estão na tabela 1.
  - O giro é o mesmo nos dois.

---

## 1. Carteiras: retorno e volatilidade anualizados (item 1)

Origem: `analises/carteiras/rodar.py` → `analises/carteiras/tabelas/carteiras_janela_toda.md|tex` e
`carteiras_2025_26.md|tex`. Os pesos são os do `adda backtest` oficial, e o acumulado bruto e o
líquido de cada linha são conferidos contra ele (diferença < 1e-12).

**Janela toda (jan/2022–mai/2026):**

| Estratégia | Regime | Acum. bruto | Acum. líq. | Anual. bruto | Anual. líq. | Vol. anual. (líq.) | Máx. DD (líq.) | Máx. DD (bruto) | Giro |
|---|---|---|---|---|---|---|---|---|---|
| BL Baseline | com | +65,1% | +57,5% | +12,0% | +10,8% | 16,4% | -14,8% | -14,4% | 0,23 |
| BL Baseline | sem | +70,1% | +62,3% | +12,8% | +11,6% | 16,7% | -13,5% | -13,2% | 0,23 |
| BL Structured | com | +61,3% | +58,8% | +11,4% | +11,0% | 17,4% | -17,3% | -17,0% | 0,07 |
| BL Structured | sem | +60,1% | +58,8% | +11,2% | +11,0% | 17,8% | -18,2% | -18,1% | 0,04 |
| BL DSPy | com | +63,4% | +59,4% | +11,8% | +11,1% | 17,6% | -17,6% | -17,2% | 0,12 |
| BL DSPy | sem | +59,6% | +56,6% | +11,2% | +10,7% | 18,0% | -18,7% | -18,7% | 0,09 |
| BL Combined | com | +46,5% | +35,1% | +9,0% | +7,1% | 18,6% | -19,2% | -18,1% | 0,39 |
| BL Combined | sem | +34,8% | +23,4% | +7,0% | +4,9% | 19,3% | -26,0% | -24,4% | 0,42 |
| BL sem views | com | +61,3% | +58,8% | +11,4% | +11,0% | 17,4% | -17,3% | -17,0% | 0,07 |
| BL sem views | sem | +60,1% | +58,8% | +11,2% | +11,0% | 17,8% | -18,2% | -18,1% | 0,04 |
| Markowitz mínimo risco | — | +58,3% | +56,8% | +11,0% | +10,7% | 14,5% | -16,4% | -16,3% | 0,04 |
| Markowitz máximo retorno | — | -3,6% | -5,2% | -0,8% | -1,2% | 22,6% | -26,1% | -26,0% | 0,08 |
| Markowitz máximo Sharpe | — | +22,8% | +21,2% | +4,8% | +4,4% | 17,3% | -18,2% | -18,1% | 0,07 |
| Pesos iguais | — | +6,0% | +5,8% | +1,3% | +1,3% | 21,2% | -24,7% | -24,6% | 0,01 |
| Ibovespa | — | +53,4% | +53,4% | +10,2% | +10,2% | 17,4% | -17,9% | -17,9% | — |

**Subperíodo 2025–26 (jan/2025–mai/2026):**

| Estratégia | Regime | Acum. bruto | Acum. líq. | Anual. bruto | Anual. líq. | Vol. anual. (líq.) | Máx. DD (líq.) | Máx. DD (bruto) | Giro |
|---|---|---|---|---|---|---|---|---|---|
| BL Baseline | com = sem | +36,3% | +34,2% | +24,4% | +23,1% | 15,8% | -9,4% | -9,1% | 0,24 |
| BL Structured | com = sem | +37,1% | +36,8% | +25,0% | +24,8% | 16,1% | -8,9% | -8,8% | 0,04 |
| BL DSPy | com = sem | +37,9% | +37,0% | +25,5% | +24,9% | 15,9% | -8,9% | -8,8% | 0,10 |
| BL Combined | com = sem | +36,3% | +32,6% | +24,5% | +22,0% | 15,7% | -9,5% | -8,9% | 0,42 |
| BL sem views | com = sem | +37,1% | +36,8% | +25,0% | +24,8% | 16,1% | -8,9% | -8,8% | 0,04 |
| Markowitz mínimo risco | — | +33,2% | +32,9% | +22,4% | +22,2% | 12,7% | -7,9% | -7,8% | 0,03 |
| Markowitz máximo retorno | — | +15,1% | +14,4% | +10,4% | +10,0% | 15,4% | -9,2% | -9,2% | 0,09 |
| Markowitz máximo Sharpe | — | +19,8% | +19,3% | +13,6% | +13,3% | 15,2% | -11,4% | -11,4% | 0,06 |
| Pesos iguais | — | +20,5% | +20,4% | +14,1% | +14,0% | 16,3% | -12,4% | -12,3% | 0,01 |
| Ibovespa | — | +36,4% | +36,4% | +24,5% | +24,5% | 16,0% | -8,9% | -8,9% | — |

Leituras:
- **Em 2025–26, "com regime" e "sem regime" são idênticos.** Os 10 meses de estresse da avaliação
  estão todos em 2022, então o regime não age nesse subperíodo.
- **A Structured é idêntica ao BL sem views.** O IC de validação dela é ≤ 0, então ela não gera views.
- **O Markowitz mínimo risco tem a menor volatilidade (14,5%)** com um retorno anualizado líquido próximo
  ao da Baseline com regime (10,7% contra 10,8%). As três carteiras de Markowitz foram refeitas em
  27/11/2026 com a mesma Σ do Black-Litterman (antes recebiam a covariância par a par sem correção).

## 2. Figuras de retorno acumulado e drawdown (item 2)

Origem: `analises/carteiras/rodar.py`. São as séries líquidas de custo de BL Baseline, BL DSPy, BL
Combined e BL sem views (todas com regime), mais Markowitz máximo Sharpe e Ibovespa. O eixo
horizontal é o **fim do mês em que o retorno aconteceu**, com o ponto 0 em jan/2022. As figuras da
CLI (`saidas/v6/backtest/figuras/`) usam o mês de formação e o retorno bruto.

- `analises/carteiras/figuras/retorno_acumulado_liquido.pdf` (e `.png`)
- `analises/carteiras/figuras/drawdown_liquido.pdf` (e `.png`)

## 3. Sensibilidade do BL (item 3)

Origem: `analises/sensibilidade/rodar.py` → `analises/sensibilidade/tabelas/sensibilidade_*.md|tex`.

Como foi feita:
- BL com regime, janela jan/2022–mai/2026. Varia um parâmetro por vez e mantém os outros no oficial:
  g = 2, teto = 10%, custo = 20 bps.
- É a mesma chamada do BL da simulação do dashboard (`alocacao.backtest.run_backtest` com
  `ParametrosAlocacao` trocados).
- A Structured fica de fora porque é igual ao BL sem views.

Conferências feitas pelo script:
- a linha oficial bate com o backtest oficial;
- **g = 1 é exatamente igual a "sem regime"**;
- o custo não muda os pesos, só o líquido. Por isso, na tabela de custo, giro e volatilidade
  praticamente não mudam.

**Fator de regime g:**

| Carteira | g | Acum. líq. | Vol. anual. (líq.) | Máx. DD (líq.) | Giro |
|---|---|---|---|---|---|
| BL Baseline | 1,0 (= sem regime) | +62,3% | 16,7% | -13,5% | 0,23 |
| BL Baseline | 1,5 | +57,0% | 16,4% | -14,5% | 0,23 |
| BL Baseline | 2,0 (oficial) | +57,5% | 16,4% | -14,8% | 0,23 |
| BL Baseline | 3,0 | +57,0% | 16,4% | -15,3% | 0,23 |
| BL Baseline | 4,0 | +56,1% | 16,5% | -15,7% | 0,23 |
| BL DSPy | 1,0 (= sem regime) | +56,6% | 18,0% | -18,7% | 0,09 |
| BL DSPy | 1,5 | +57,3% | 17,7% | -18,1% | 0,11 |
| BL DSPy | 2,0 (oficial) | +59,4% | 17,6% | -17,6% | 0,12 |
| BL DSPy | 3,0 | +58,3% | 17,6% | -17,9% | 0,13 |
| BL DSPy | 4,0 | +57,3% | 17,6% | -18,3% | 0,13 |
| BL Combined | 1,0 (= sem regime) | +23,4% | 19,3% | -26,0% | 0,42 |
| BL Combined | 1,5 | +29,9% | 18,7% | -21,8% | 0,40 |
| BL Combined | 2,0 (oficial) | +35,1% | 18,6% | -19,2% | 0,39 |
| BL Combined | 3,0 | +37,9% | 18,6% | -17,9% | 0,38 |
| BL Combined | 4,0 | +38,3% | 18,6% | -17,7% | 0,38 |
| BL sem views | 1,0 (= sem regime) | +58,8% | 17,8% | -18,2% | 0,04 |
| BL sem views | 1,5 | +57,3% | 17,5% | -17,6% | 0,06 |
| BL sem views | 2,0 (oficial) | +58,8% | 17,4% | -17,3% | 0,07 |
| BL sem views | 3,0 | +57,8% | 17,4% | -17,6% | 0,08 |
| BL sem views | 4,0 | +56,7% | 17,4% | -18,0% | 0,08 |

**Teto por ativo:**

| Carteira | Teto | Acum. líq. | Vol. anual. (líq.) | Máx. DD (líq.) | Giro |
|---|---|---|---|---|---|
| BL Baseline | 5% | +55,6% | 16,8% | -15,0% | 0,21 |
| BL Baseline | 10% (oficial) | +57,5% | 16,4% | -14,8% | 0,23 |
| BL Baseline | 15% | +54,1% | 16,3% | -15,2% | 0,23 |
| BL Baseline | 20% | +53,6% | 16,3% | -15,3% | 0,23 |
| BL DSPy | 5% | +55,9% | 18,1% | -17,9% | 0,11 |
| BL DSPy | 10% (oficial) | +59,4% | 17,6% | -17,6% | 0,12 |
| BL DSPy | 15% | +54,7% | 17,5% | -18,4% | 0,12 |
| BL DSPy | 20% | +53,6% | 17,5% | -18,9% | 0,12 |
| BL Combined | 5% | +36,6% | 18,9% | -18,2% | 0,36 |
| BL Combined | 10% (oficial) | +35,1% | 18,6% | -19,2% | 0,39 |
| BL Combined | 15% | +31,4% | 18,6% | -21,1% | 0,40 |
| BL Combined | 20% | +30,5% | 18,6% | -21,6% | 0,40 |
| BL sem views | 5% | +55,1% | 17,9% | -17,7% | 0,07 |
| BL sem views | 10% (oficial) | +58,8% | 17,4% | -17,3% | 0,07 |
| BL sem views | 15% | +53,5% | 17,2% | -17,5% | 0,07 |
| BL sem views | 20% | +52,7% | 17,2% | -17,6% | 0,07 |

**Custo por perna:**

| Carteira | Custo | Acum. líq. | Vol. anual. (líq.) | Máx. DD (líq.) | Giro |
|---|---|---|---|---|---|
| BL Baseline | 0 bps | +65,1% | 16,4% | -14,4% | 0,23 |
| BL Baseline | 20 bps (oficial) | +57,5% | 16,4% | -14,8% | 0,23 |
| BL Baseline | 50 bps | +46,8% | 16,4% | -15,4% | 0,23 |
| BL Baseline | 100 bps | +30,5% | 16,4% | -16,9% | 0,23 |
| BL DSPy | 0 bps | +63,4% | 17,6% | -17,2% | 0,12 |
| BL DSPy | 20 bps (oficial) | +59,4% | 17,6% | -17,6% | 0,12 |
| BL DSPy | 50 bps | +53,6% | 17,7% | -18,1% | 0,12 |
| BL DSPy | 100 bps | +44,5% | 17,8% | -19,8% | 0,12 |
| BL Combined | 0 bps | +46,5% | 18,6% | -18,1% | 0,39 |
| BL Combined | 20 bps (oficial) | +35,1% | 18,6% | -19,2% | 0,39 |
| BL Combined | 50 bps | +19,7% | 18,6% | -21,0% | 0,39 |
| BL Combined | 100 bps | -2,3% | 18,6% | -26,1% | 0,39 |
| BL sem views | 0 bps | +61,3% | 17,4% | -17,0% | 0,07 |
| BL sem views | 20 bps (oficial) | +58,8% | 17,4% | -17,3% | 0,07 |
| BL sem views | 50 bps | +55,3% | 17,5% | -17,9% | 0,07 |
| BL sem views | 100 bps | +49,5% | 17,6% | -18,7% | 0,07 |

Leituras:
- **g:**
  - Para a Combined, quanto maior o g, melhor: o acumulado vai de +23,4% (g = 1) a +38,3% (g = 4),
    e o drawdown de −26,0% a −17,7%.
  - Para a Baseline, o melhor é g = 1, ou seja, sem regime.
  - DSPy e BL sem views ficam quase iguais entre g = 1,5 e 4.
- **Teto:** 10% é o melhor ou quase o melhor para três das quatro carteiras. A Combined vai um pouco
  melhor com 5%.
- **Custo:** a Combined gira 0,39 por mês e zera o acumulado com 100 bps (−2,3%). DSPy e BL sem views
  giram pouco e quase não sentem o custo.

## 4. Regime: grade de λ com κ² = 4 (item 4)

Origem: `analises/regime_descricao/rodar.py` → `analises/regime_descricao/tabelas/grade_lambda_k4.md|tex`.
A grade foi refeita só no treino (142 meses, mar/2010–dez/2021) e bate com
`regime/resultados_v2/grid_search.csv`.

| λ | Persistência média (meses) | Separação | Trocas de estado | Válido |
|---|---|---|---|---|
| 0 | 2,3 | 0,157 | 60 | não (< 3 meses) |
| 1 | 10,9 | 0,128 | 12 | sim |
| 2 | 12,9 | 0,130 | 10 | sim |
| 5 (oficial) | 20,3 | 0,104 | 6 | sim |
| 10 | 23,7 | 0,094 | 5 | sim |
| 20 | 47,3 | 0,063 | 2 | sim |
| 50 | 142,0 | 0,000 | 0 | sim |

Definições:
- **λ (penalidade de troca):** custo cobrado cada vez que o modelo troca de estado. Quanto maior,
  menos trocas.
- **κ²:** limita quantas das 8 entradas o modelo usa de fato.
- **Persistência:** meses / (trocas + 1).
- **Separação:** fração da variação das entradas padronizadas explicada pelo estado, como um R².

**Ponto para o texto: o λ = 5 não é o de maior separação.** Pelo critério "maior separação com
persistência ≥ 3 meses", o escolhido seria o λ = 2. A escolha foi validada contra crises conhecidas
(`.claude/etapa_4_status.md`):
- λ = 1 e 2 trocavam de estado sem bater com nenhum episódio real;
- λ = 5 e λ = 10 coincidem nos episódios óbvios: estresse em 2011 (dívida americana e euro) e de
  fev/2020 a fev/2021 (Covid);
- ficou o λ = 5, a menor penalidade que chega a esse resultado.

O texto deve dizer "validação contra episódios", não "máxima separação". **O κ² não muda nada nessa
faixa:** com λ = 5, os valores de 2 a 8 dão exatamente o mesmo resultado no treino.

## 5. Ibovespa (e S&P 500) por estado (item 5)

Origem: `analises/regime_descricao/rodar.py` → `tabelas/por_estado_ibov.md|tex`,
`tabelas/por_estado_sp.md|tex` e `tabelas/correlacao_vix.md|tex`. As médias e volatilidades são
**mensais**. O S&P 500 (^GSPC, em dólar, fechamento do último pregão do mês) vem do yfinance e está
guardado em `analises/regime_descricao/sp500_mensal.csv`.

**Como o regime entra na carteira:**
1. O rótulo do mês t usa os dados até o fim de t. O IPCA entra com 1 mês de defasagem (o de t − 1),
   por causa da data de divulgação do IBGE.
2. O modelo **classifica o mês que acabou de fechar**; não prevê o mês seguinte.
3. O rótulo multiplica δ e Ω da carteira formada no fim de t, que rende em t + 1.

Isso aposta que o estado persiste (20 meses em média no treino). Por isso há duas colunas:
- **no mês:** o retorno do próprio mês rotulado. Descreve o estado.
- **no mês seguinte:** o retorno do mês em que a carteira formada com aquele rótulo rende. É o que
  importa para a alocação.

**Ibovespa:**

| Período | Rótulo | Estado | Meses | No mês: média | vol. | No mês seguinte: média | vol. | VIX médio |
|---|---|---|---|---|---|---|---|---|
| Treino (mar/2010–dez/2021) | do ajuste | calmo | 120 | +0,66% | 5,48% | +0,40% | 5,57% | 16,2 |
| Treino (mar/2010–dez/2021) | do ajuste | estresse | 22 | -0,21% | 10,04% | +1,29% | 9,79% | 30,9 |
| Treino (mar/2010–dez/2021) | online | calmo | 114 | +0,66% | 5,51% | +0,28% | 5,60% | 15,8 |
| Treino (mar/2010–dez/2021) | online | estresse | 28 | -0,03% | 9,16% | +1,57% | 8,89% | 29,2 |
| Avaliação (jan/2022–mai/2026) | online | calmo | 43 | +1,48% | 4,78% | +0,86% | 4,95% | 17,1 |
| Avaliação (jan/2022–mai/2026) | online | estresse | 10 | -0,62% | 6,21% | +1,24% | 5,58% | 26,5 |

**S&P 500 (US$):**

| Período | Rótulo | Estado | Meses | No mês: média | vol. | No mês seguinte: média | vol. | VIX médio |
|---|---|---|---|---|---|---|---|---|
| Treino | do ajuste | calmo | 120 | +1,29% | 3,19% | +0,92% | 3,37% | 16,2 |
| Treino | do ajuste | estresse | 22 | +0,17% | 6,98% | +1,65% | 6,60% | 30,9 |
| Treino | online | calmo | 114 | +1,26% | 3,09% | +0,70% | 3,32% | 15,8 |
| Treino | online | estresse | 28 | +0,51% | 6,57% | +2,40% | 5,96% | 29,2 |
| Avaliação | online | calmo | 43 | +1,62% | 3,80% | +1,21% | 3,98% | 17,1 |
| Avaliação | online | estresse | 10 | -1,73% | 7,02% | +0,44% | 6,95% | 26,5 |

**Correlação da variação mensal do VIX com o retorno do índice no mesmo mês:**

| Período | corr(ΔVIX, Ibovespa) | corr(ΔVIX, S&P 500) |
|---|---|---|
| Treino (mar/2010–dez/2021) | −0,51 | −0,81 |
| Avaliação (jan/2022–mai/2026) | −0,24 | −0,79 |

Leituras:
- **O regime separa bem a volatilidade, não a direção.** No próprio mês, o estresse tem retorno mais
  baixo e volatilidade maior, o que é quase por construção.
- **No mês seguinte a um mês de estresse, o Ibovespa rendeu em média *mais* do que depois de um mês
  calmo, com volatilidade maior.** Na avaliação foi +1,24% contra +0,86%; no treino (online), +1,57%
  contra +0,28%.
  - Reduzir o risco no estresse (δ × 2) protege contra a volatilidade, mas abre mão de repiques.
  - Isso é coerente com a sensibilidade: o regime ajuda a Combined e atrapalha a Baseline.
  - Ressalva: são só 10 meses de estresse na avaliação, todos em 2022.
- **O VIX acompanha muito mais o mercado americano.** A correlação com o S&P 500 fica em −0,8 nos dois
  períodos. Com o Ibovespa, cai de −0,51 no treino para −0,24 na avaliação.
  - É a mesma limitação já registrada no regime: o modelo captura estresse global e não a crise
    doméstica de 2015–16. Dela, o rótulo online marca só dois meses (ago–set/2015), junto com um
    salto do VIX.
  - O VIX é a entrada de maior peso no SJM: peso 0,98, contra 0,53 da volatilidade do mercado
    brasileiro (`regime/resultados_v2/regime_final.json`).
- **O rótulo online dá mais meses de estresse no treino que o rótulo do ajuste (28 × 22).** O online
  entra e sai do estado com atraso, porque não pode revisar um mês com o que veio depois.

## 6–7. Figuras do regime (itens 6 e 7)

Origem: `analises/regime_descricao/rodar.py`. O fundo mostra o regime online oficial (verde = calmo,
vermelho = estresse), e a linha tracejada marca jan/2022. **Antes da linha o rótulo é dentro da
amostra:** o modelo foi ajustado com 2010–2021, mesmo que cada mês seja rotulado só com os dados até
ele. **Depois da linha é fora da amostra.** O script confere que o SJM refeito com λ = 5 e κ² = 4
reproduz os rótulos do artefato oficial.

- `analises/regime_descricao/figuras/regime_ibovespa.pdf` (e `.png`): Ibovespa com base 100 em
  fev/2010.
- `analises/regime_descricao/figuras/regime_ibovespa_sp500.pdf` (e `.png`): a mesma figura com o
  S&P 500 em dólar.
- `analises/regime_descricao/figuras/regime_configuracoes_sjm.pdf` (e `.png`): 6 painéis
  empilhados, com o oficial marcado. **Só para análise ou apêndice; nenhuma escolha muda por causa
  dela.**

Resumo dos painéis (`tabelas/configuracoes_sjm.md|tex`):

| Configuração | Meses em estresse no treino (de 142) | Trocas no treino | Meses em estresse na avaliação (de 53) |
|---|---|---|---|
| λ = 1, κ² = 4 | 21 | 14 | 8 |
| λ = 2, κ² = 4 | 22 | 14 | 8 |
| λ = 5, κ² = 4 (oficial) | 28 | 8 | 10 |
| λ = 10, κ² = 4 | 31 | 6 | 12 |
| λ = 5, κ² = 2 | 28 | 8 | 10 |
| λ = 5, κ² = 8 | 28 | 8 | 10 |

## 8. Pool de candidatas por tipo de dado (item 8)

Origem: `analises/features_pool/rodar.py` → `analises/features_pool/resultado.md`.
- O pool são as 120 candidatas aceitas nas rodadas oficiais 1 e 2 (`mega_brain/candidates/manifest_v3.jsonl`).
- O Top-10 é o aprovado na v6 (`artefatos/v6/features_aprovadas.json`).
- O tipo de dado é definido pelas colunas do painel que o código usa. Todas as 120 tiveram coluna
  detectada, e uma amostra de 6 foi conferida à mão.

| Conjunto | Rota | Só Trends | Trends + outra fonte | Sem Trends | Total |
|---|---|---|---|---|---|
| Pool | Structured | 15 | 38 | 7 | 60 |
| Pool | DSPy | 5 | 40 | 15 | 60 |
| Top-10 | Structured | 1 | 7 | 2 | 10 |
| Top-10 | DSPy | 1 | 6 | 3 | 10 |

Candidatas do pool por família do Trends (uma candidata pode usar várias):

| Rota | ticker | empresa | setor | macro |
|---|---|---|---|---|
| Structured | 34 | 10 | 9 | 10 |
| DSPy | 13 | 10 | 12 | 17 |

**Leitura:** a maioria das candidatas combina atenção com outra fonte. A Structured usa mais o Trends
do ticker; a DSPy usa mais os termos macro e gera mais candidatas sem Trends.

## 9. Exemplo do Top-10 de cada rota (item 9)

Origem: `analises/features_pool/resultado.md`, onde está o código completo. A seleção vale a 1ª
colocada pela pontuação do Top-10 (IC + Sharpe na descoberta). A descoberta é 2019–2021, só com
membros do índice e alvo = retorno em excesso sobre o Ibovespa. O Sharpe é o de uma carteira
dólar-neutra com peso igual ao z-score da feature.

- **Structured, id 78 (rodada 2):**
  - Números na descoberta: IC +0,0527 e Sharpe +1,21.
  - Colunas: `preco`, `usd_brl_ptax` e `trends_macro_dolar`.
  - Fórmula: z-score temporal da atenção ao "dólar" × correlação móvel de 12 meses entre o retorno do
    ativo e a variação da PTAX.
  - Justificativa gerada pela LLM (trecho): "Quando a atenção macro ao dólar dispara acima do seu
    próprio histórico [...] espera-se que o reposicionamento de investidores seja diferenciado
    conforme a sensibilidade histórica de cada ação ao câmbio [...]".
- **DSPy, id 41 (rodada 1):**
  - Números na descoberta: IC +0,0543 e Sharpe +1,60.
  - Colunas: `margem_liquida` e `trends_macro_inflacao`.
  - Fórmula: z-score temporal da atenção à "inflação" × margem líquida.
  - Justificativa gerada pela LLM (trecho): "Um pico de atenção de busca por 'inflação' acima do
    padrão histórico funciona como sinal de regime de ansiedade inflacionária [...] empresas com margem
    líquida elevada têm maior poder de repasse de custos [...]".

**Observação para o texto:** nas duas, o termo de atenção é macro, com o mesmo valor para todos os
ativos no mês.
- Depois do z-score entre ativos, ele não ordena os ativos: só escala e, quando fica abaixo do
  próprio histórico, **inverte o sinal** da inclinação dada pelo fundamento (câmbio ou margem).
- A atenção funciona como um interruptor mensal de uma estratégia fundamentalista, não como sinal por
  ativo.

## 10. Prompts e glossário para o apêndice (item 10)

Já existem em `analises/prompts_apendice/`:
- `A_base_de_conhecimento.md`: schema do painel, glossário econômico e restrições técnicas;
- `B_structured_prompting.md`: instrução e mensagem por chamada;
- `C_dspy_mipro.md`: assinatura e instruções escolhidas pelo MIPRO.

**Não regerar.** Esses arquivos mostram o prompt **usado nas rodadas oficiais**. Hoje a base de
conhecimento tem uma seção nova, "Invariância à escala do Google Trends", com a orientação sobre os
zeros. Ela entrou em 23/11/2026, **depois** das rodadas oficiais (commit 5ada2e1), a partir do teste
de tempo (`analises/geracao_llm/tempo_rodada.md`).

Nota sugerida para o apêndice: "A regra de invariância à escala foi aplicada na validação e na
escolha do Top-10 (v5), mas não constava do prompt das rodadas oficiais. Ela foi acrescentada à base
de conhecimento depois, com uma orientação sobre os meses zerados do Trends. A aceitação da rota
Structured passou de 18% (rodada de tempo, 90 tentativas, sem a regra) para 90% (teste de 10
tentativas, com a regra)."

## 11. Estudo de caso: decisão de set/2022, mês de estresse (item 11)

Origem: `analises/estudo_caso/rodar.py`. A carteira é a mesma do `adda allocate --mes 2022-09` e da
linha do backtest: Combined com regime, carteira válida para out/2022. Arquivos:
`analises/estudo_caso/resultado.md`, `carteira.json` e `relatorio.pdf` (o PDF do allocate).

Dados do mês:
- **Regime e δ:** estresse (g = 2). O δ implícito saiu −0,43, então entrou o δ de contingência 2,5, e
  o δ efetivo no otimizador é δ · g = 5,0.
- **Views:** IC de validação +0,0129; views em 65 dos 84 ativos investíveis.
- **Carteira:** 42 ativos.
- **Excluídos por histórico curto (< 24 meses):** ASAI3, AUAU3, BRAV3, CASH3, CMIN3, IGTI11, RAIZ4 e
  RDOR3. Nenhum excluído por liquidez.

| Ativo | Peso na carteira | Peso no Ibovespa | Diferença | Π (prior) | Q (view) | Q − Π |
|---|---|---|---|---|---|---|
| VIVT3 | 10,0% | 0,9% | +9,1% | +0,14% | +0,17% | +0,03% |
| VALE3 | 10,0% | 16,3% | −6,3% | +0,96% | +0,85% | −0,11% |
| KLBN11 | 6,5% | 0,6% | +5,8% | +0,19% | +0,30% | +0,11% |
| BBDC4 | 0,0% | 5,1% | −5,1% | +1,06% | — | — |
| CPFE3 | 4,9% | 0,3% | +4,6% | +0,51% | +0,54% | +0,03% |
| PETR4 | 2,9% | 6,8% | −3,9% | +1,57% | +1,69% | +0,12% |
| EGIE3 | 4,1% | 0,5% | +3,6% | +0,42% | +0,43% | +0,01% |
| WEGE3 | 5,9% | 2,4% | +3,5% | +0,34% | +0,29% | −0,05% |
| PETR3 | 1,6% | 4,4% | −2,8% | +1,50% | +1,61% | +0,11% |
| B3SA3 | 1,0% | 3,8% | −2,8% | +0,94% | +0,90% | −0,05% |

Π e Q estão em retorno mensal. Q − Π = IC · σ · z.

Mudanças contra ago/2022:
- **Entradas:** AMER3, AZZA3, CRFB3, ITSA4, SUZB3, TOTS3.
- **Saídas:** BEEF3, CMIG4, GGBR4, GOAU4, HYPE3.

**Leitura principal: no estresse, quem move a carteira é o regime, não as views.**
- As views são minúsculas: |Q − Π| ≤ 0,12% ao mês, porque o IC é pequeno.
- Refazendo o mesmo mês **sem views**, metade da carteira já muda só pelo regime: a distância
  (½ Σ |Δpeso|) entre o BL sem views com estresse e o BL sem views sem regime é **0,50**.
- As views da Combined acrescentam só **0,115** em cima disso.
- VIVT3, CPFE3, EGIE3, KLBN11 e WEGE3 sobem por causa do regime. O mecanismo é este: com δ · g maior
  e os pesos somando 1, o ótimo se aproxima da carteira de mínima variância, que é defensiva.
- A BBDC4 fica sem view porque o modelo da Combined (XGBoost, uma árvore) descarta o ativo que tem
  alguma feature faltando no mês. As redes repetem o último valor. Sem view, a BBDC4 sai pelo mesmo
  efeito do regime.

Conta feita à parte com `alocacao.backtest.detalhar_mes`; não há arquivo próprio.

## 12. Versões das bibliotecas (item 12)

Origem: `uv.lock`, com Python 3.13. As versões também ficam em `artefatos/v6/manifesto.json`.

| Pacote | Versão | Pacote | Versão |
|---|---|---|---|
| numpy | 2.5.1 | xgboost | 3.3.0 |
| pandas | 3.0.3 | torch | 2.13.0 |
| python-bcb | 0.4.0 | scipy | 1.18.0 |
| yfinance | 1.5.1 | jumpmodels | 0.1.1 |
| anthropic | 0.117.0 | riskfolio-lib | 7.3.0 |
| dspy | 3.2.1 | cvxpy | 1.9.2 |
| scikit-learn | 1.9.0 | dash | 4.5.1 |
| requests | 2.34.2 | plotly | 6.9.0 |

## 13. Filtro de liquidez: unidade e efeito (item 13)

Origens: `alocacao/covariancia.py` (`retorno_realizado`), `config/v6.yaml` e a coluna
`Volume$|Em moeda orig|em milhares` do export da Economatica.

- **Unidade: milhares de reais.** O corte de 50.000 corresponde a **R$ 50 milhões de volume financeiro
  no mês anterior**, ≈ R$ 2,4 milhões por dia útil.
- **Quase não exclui ninguém:** 10 de 14.598 ativos-mês membros do índice entre 2010 e 2026 (0,07%).
  Na janela de avaliação foram dois casos: CPLE5 em nov/2025 (volume ≈ 0) e RENT4 em jan/2026 (R$ 13
  milhões).
- **Para comparação:** o menor membro em jun/2024 era a DXCO3, com R$ 363 milhões por mês (7 vezes o
  corte); a PETR4 tinha R$ 25 bilhões.
- A regra de entrada no próprio Ibovespa já exige liquidez. O filtro é uma rede de segurança, e o
  universo efetivo é "membros do índice com 24 meses de histórico".

Conta feita no painel com `painel.construir_painel()`; não há arquivo próprio.

## 14. Tempo de cada etapa, da extração à alocação

Origem: `analises/tempos_etapas/rodar.py` → `analises/tempos_etapas/resultado.md`. Medições:
- **Ciclo de decisão:** medido de ponta a ponta pela CLI em 23/11/2026, com a máquina parada
  (`rodar_cli.py` → `cli.jsonl` e `cli_etapas.jsonl`).
- **Trends:** estimado por uma amostra de 10 termos (`trends_amostra.py` → `trends_amostra.jsonl`).
- **Pesquisa:** do registro de tempos (`relatorio/resultados/tempos_execucao.jsonl`).
- **Máquina:** MacBook Apple Silicon, 10 CPUs, 16 GB de RAM. Memória não foi medida.

| Ciclo | Etapa | Tempo | Detalhe e origem |
|---|---|---|---|
| Mensal | Extração: macro (BCB/IBGE), VIX e fatores | 18,8 s | macro 7,2 s, VIX 1,9 s, fatores 3,3 s; medido (`adda update-data`) |
| Mensal | Extração: Google Trends (345 termos, SerpApi) | ≈ 41 min | estimado: 4,2 s por busca na amostra + 3 s de pausa entre buscas; faixa de 32 min (só termos pouco buscados) a 51 min (só muito buscados) |
| Mensal | Extração: Economatica (importação e conferência) | 18,9 s | medido (`adda update-data --fontes economatica`; conversão 0,6 s, o resto é a conferência e o universo); a exportação é manual (ver abaixo) |
| Mensal | Carteira do mês + PDF (previsões, regime, BL) | 11,2 s | medido (`adda allocate`) |
| Anual | Treino: 4 configurações × 5 blocos anuais × 10 sementes | 2,0 min | medido (`adda train`) |
| Uma vez | Regime: ajuste do SJM (treino até dez/2021) | 7,9 s | medido (`adda regime`); todo mês só decodifica, dentro do allocate |
| Reprodução | Backtest completo da avaliação | 1,3 min | medido (`adda backtest`); o BL de uma estratégia na janela leva ≈ 1,5 s |
| Pesquisa | Geração de features: Structured | 14,4 s por tentativa | rodada de tempo: 21,5 min em 90 tentativas |
| Pesquisa | Compilação MIPRO (DSPy) | 16,0 min por rodada | rodada de tempo |
| Pesquisa | Geração de features: DSPy | 37,0 s por tentativa | rodada de tempo: ≈ 32 min em 52 tentativas (log) |
| Pesquisa | Geração das 2 rodadas oficiais (138 tentativas + 2 MIPRO) | ≈ 88 min | estimado: tentativas oficiais × tempo por tentativa + 2 compilações |
| Pesquisa | Seleção de modelo e hiperparâmetros (16 tunings + 4 repontuações) | 24,8 min | medido na seleção da v6 (22/11/2026) |
| Pesquisa | Previsões walk-forward dos 4 vencedores | 1,4 min | Baseline 17 s, Structured 27 s, DSPy 30 s, Combined 9 s |
| Pesquisa | Ablação do Trends por ativo (100 sementes) | 21,1 min | 12,7 s por semente |
| Pesquisa | Ablação do Trends macro (100 sementes) | 18,1 min | 10,9 s por semente |

Resumo:
- **Ciclo mensal:** 49 s de máquina (update-data de macro, VIX e fatores + importação da Economatica +
  allocate), mais ≈ 41 min de coleta do Trends e a exportação manual da Economatica.
- **Uma vez por ano:** mais 2 min de treino.
- **Gargalo:** a coleta do Trends, limitada pela API, não o processamento.
- **Todos os comandos da CLI em sequência** (update-data, train, regime, backtest, allocate): 3,9 min.
- **Reprodutibilidade:** o retreino do zero pela CLI reproduz a v6 oficial. Nos 1.164 números do
  backtest com views a maior diferença é 2,2e-15, e o backtest sem views bate bit a bit.

Amostra do Trends: os 5 termos sem nenhum mês zerado (os mais buscados) levaram em média 5,8 s por
busca. Os 5 com 99,5% de meses zerados (os menos buscados) levaram 2,6 s. A variação entre buscas é
grande (de 1,1 a 12,8 s), então a popularidade explica pouco.

**Economatica: a conferência recusou o export de 23/11/2026, e com razão.** Origem:
`analises/tempos_etapas/conferencia_economatica_2026-11-23.md`.
- **Arquivos usados:** preço e volume, Ibovespa e composição vieram de exports novos, até nov/2026.
  O `fundamentos.csv` disponível veio no layout do projeto de fatores (16 colunas em vez de 21) e não
  havia cadastro. Para medir o caminho completo, fundamentos e cadastro foram regravados do snapshot em
  uso, que tem o mesmo tamanho de um export real.
- **O que a conferência pegou:** o export não tinha as 65 ações do setor financeiro (BBAS3, BBDC3/4,
  ITUB4, SANB11, BPAC11...). A cobertura ficou em 94,1% dos ativos-mês (mínimo 99%) e a composição do
  índice em 92,5% (mínimo 99%).
- **Provável causa:** a consulta veio do projeto de fatores, cuja metodologia (NEFIN) exclui empresas
  financeiras.
- **O resto bate:** preço (24.017 retornos mensais), volume e Ibovespa bateram 100% com o snapshot no
  período em comum.
- **Tempos:** a recusa levou 15,8 s. O caminho completo, aceitando as divergências só para medir, levou
  18,9 s. O snapshot foi descartado em seguida.
- **Para o texto:** a conferência impediu que uma atualização sem o setor financeiro entrasse sem
  aviso. O setor pesa 29% do Ibovespa em jul/2026, pela composição do snapshot em uso.
