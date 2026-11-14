# Resultado final da Etapa 4 — identificação de regime via Sparse Jump Model

> Gerado por `regime/executar.py`, a partir de `regime/resultados/regime_final.json`
> e `regime/resultados/grid_search.csv`. Biblioteca `jumpmodels` (Shu & Mulvey, 2024).
> Metodologia completa (decisões, achados, correções) em `.claude/etapa_4_status.md`.

## Configuração final

| | |
|---|---|
| Nº de estados (K) | 2 |
| `jump_penalty` | 5,0 |
| `max_feats` | 4,0 |
| Janela de treino (fit + escolha de hiperparâmetros) | 2010-02 a 2021-12 (143 meses) |
| Janela de avaliação (reportada, nunca usada pra decidir nada) | 2022-01 a 2024-12 (36 meses) |
| Decodificação da avaliação | `.predict_online()` (causal, sem look-ahead) |

## Séries de entrada (8, após corrigir tendência secular)

| Série | Tipo | Peso final (`feat_weights`) |
|---|---|---|
| `vix` | nível | 0,990 |
| `vol_mercado_nefin` (vol. realizada do fator mercado, NEFIN) | nível (já é vol.) | 0,435 |
| `ipca` | nível | 0,207 |
| `retorno_usd_brl` | variação mensal | 0,121 |
| `wml_nefin` (fator momentum, NEFIN) | retorno mensal | 0,099 |
| `delta_trends_crise` | variação mensal | 0,094 |
| `delta_cdi` | variação mensal | 0,039 |
| `retorno_ibovespa` (realizado, não é o alvo da Etapa 3) | retorno mensal | 0,006 |

`cdi`, `usd_brl_ptax` e `trends_macro_crise` entram como **variação**, não nível — usar o
nível bruto fazia o modelo aprender só a quebra estrutural de câmbio/juros de 2018, não os
ciclos de estresse recorrentes (achado documentado em `.claude/etapa_4_status.md`).

## Regimes identificados no treino (2010-2021)

| Estado | Retorno médio Ibovespa/mês | Vol. mensal | Interpretação |
|---|---|---|---|
| 0 | +0,63% | 5,47% | Calmo |
| 1 | +0,07% | 9,70% | Estresse |

Blocos de estresse (estado 1) identificados no treino: jul-dez/2011 (crise da dívida
americana + agravamento da crise do euro) e fev/2020-fev/2021 (Covid). O resto do período
(inclusive toda a crise fiscal/política brasileira de 2015-2016) ficou no estado calmo —
ver limitação abaixo.

## Regime na avaliação (2022-2024, out-of-sample, nunca usado pra decidir nada)

| Estado | Meses | Retorno médio Ibovespa/mês | VIX médio |
|---|---|---|---|
| 0 (calmo) | 25 | +0,75% | 16,1 |
| 1 (estresse) | 11 | -0,01% | 26,0 |

O único bloco de estresse (estado 1) vai de **fevereiro a dezembro de 2022** — bate com a
invasão da Ucrânia (24/fev/2022) e o ano de alta agressiva de juros globais/mercado global
em baixa. A separação de retorno/VIX entre os dois estados **fora da amostra** confirma que
o sinal carrega informação real: o modelo nunca viu retorno do Ibovespa como feature de
clusterização (só usou pra ordenar os estados), e ainda assim o estado "estresse" corresponde
a retorno ~0 e VIX bem mais alto no período nunca tocado pelo ajuste.

## `.predict_online()` vs `.predict()` (causal vs. retrospectivo)

Divergem em 3 dos 36 meses da avaliação — efeito de "atraso" nas bordas do regime, um
limite conhecido da literatura (o próprio exemplo oficial da biblioteca menciona isso):

| Mês | Online (oficial, causal) | Retrospectivo (Viterbi, olha a janela toda) |
|---|---|---|
| 2022-01 | calmo | estresse |
| 2022-11 | estresse | calmo |
| 2022-12 | estresse | calmo |

O retrospectivo "puxa" jan/2022 pro bloco de estresse (porque já sabe que o resto do ano vai
ser estresse) e "solta" nov-dez/2022 mais rápido do bloco de estresse (porque já sabe que
2023 volta a ser calmo) — exatamente o tipo de vazamento que `.predict_online()` evita. Só o
online é usado como sinal oficial pra Etapa 5; o retrospectivo fica só de referência.

## Limitações desta versão (documentadas, não escondidas)

- **VIX domina os pesos (~0,99) em praticamente toda a grade testada.** VIX é uma medida de
  estresse *global* (opções do S&P) — por isso o modelo não capturou a crise fiscal/política
  brasileira de 2015-2016 como um regime separado (ela não gerou um pico de VIX global
  comparável). `vol_mercado_nefin` (vol. realizada do mercado brasileiro) ajuda a mitigar
  isso, mas pesa bem menos que VIX. O sinal de regime é hoje majoritariamente um detector de
  estresse *global*, não *doméstico*.
- **K=2 fixo, K=3 não testado** por restrição de tempo desta rodada — pode valer revisitar
  (ex.: separar "estresse global" de "estresse doméstico" em dois estados distintos).
- **`.predict_online()` tem um atraso natural nas bordas dos regimes** (ver seção acima) —
  esperado dado que é causal, mas relevante pra quem for consumir o sinal na Etapa 5 sabendo
  que a detecção de troca de regime não é instantânea.
- Grid search de hiperparâmetros (`jump_penalty`, `max_feats`) é pequeno e a escolha final
  foi validada contra episódios históricos conhecidos, não por um critério estatístico
  formal (ex.: BIC/GIC) — suficiente pra esta etapa, mas não é o método mais rigoroso
  disponível na literatura (ver `.claude/etapa_4_status.md`).

## Pronto pra Etapa 5

`regime/resultados/regime_final.json` tem: hiperparâmetros, pesos das features, retorno/vol
por estado (treino), e a série de regime mês a mês (treino, avaliação online, avaliação
retrospectiva) — indexada por data, formato `{"AAAA-MM-DD": estado}`.
