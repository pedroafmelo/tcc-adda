# Consolidação da Etapa 2 — 4 configurações (Baseline / Structured / DSPy / Combined)

> Gerado a partir de `mega_brain/candidates/manifest.jsonl` via
> `mega_brain/consolidacao.py::montar_configuracoes()`. Critério de seleção:
> Top-10 por rota (ranqueado por `ic_medio + sharpe`), Baseline entra inteiro
> (5 features fixas), Combined é a união simples dos dois Top-10 (20 no
> total, sem re-ranquear). Todas as métricas abaixo são calculadas **só na
> janela de descoberta** (jan/2019–dez/2021) — nunca na janela de avaliação
> (2022–2024), que fica reservada pro reporte final na Etapa 3.

**Importante sobre o que esses números significam**: `IC` e `Sharpe` aqui
são métricas **por feature individual** (não de modelo nem de estratégia) —
medem se aquela feature sozinha, olhada isoladamente mês a mês, carrega
algum sinal cross-sectional sobre o retorno excedente do mês seguinte. É um
filtro de qualidade da Etapa 2, não o resultado final do projeto.

## Tabela comparativa

| Config | n | IC médio | IC mediano | Sharpe médio | Sharpe mediano |
|---|---|---|---|---|---|
| Baseline | 5 | +0,0229 | +0,0194 | -0,1060 | -0,0314 |
| Structured | 10 | +0,0063 | +0,0050 | +0,4333 | +0,3735 |
| DSPy | 10 | +0,0221 | +0,0267 | +0,7690 | +0,5949 |
| Combined | 20 | +0,0142 | +0,0105 | +0,6011 | +0,5730 |

A mediana importa mais que a média pro Baseline: a média de Sharpe
(-0,1060) é negativa só por causa de uma feature ruim puxando o número pra
baixo — a mediana (-0,0314) mostra que o "baseline típico" não é tão ruim
quanto a média sugere.

### Melhor e pior de cada config (por `ic_medio + sharpe`)

| Config | Melhor | IC / Sharpe | Pior | IC / Sharpe |
|---|---|---|---|---|
| Baseline | Size (log valor de mercado, invertido) | +0,0359 / +0,9665 | Atenção bruta do Trends (sem transformação) | -0,0299 / -2,0275 |
| Structured | id=23 — descasamento fundamento×atenção de notícia | +0,0321 / +0,9238 | id=31 — distância ao pico histórico de atenção | -0,0276 / +0,1024 |
| DSPy | id=52 — alavancagem × choque cambial | +0,0696 / +1,5215 | id=51 — receita real × liquidez defasada | -0,0128 / +0,1992 |
| Combined | id=52 (mesma do DSPy) | +0,0696 / +1,5215 | id=31 (mesma do Structured) | -0,0276 / +0,1024 |

## Discussão qualitativa — que temas econômicos cada config cobre

**Baseline**: 5 fatores clássicos da literatura, ortogonais entre si e sem
nenhum processamento de atenção — Momentum, Value (earnings yield), Size,
Qualidade (ROE) e Atenção bruta do Trends (sem transformação, só de
referência). Interessante: o próprio Momentum sozinho tem o segundo melhor
IC do pool inteiro (+0,0785) — maior que qualquer candidata Structured ou
DSPy individualmente. A Atenção bruta (sem processamento) foi a pior feature
de toda a Etapa 2 (Sharpe -2,03) — sugere que atenção do Trends *sem*
nenhuma transformação (aceleração, comparação entre categorias, interação
com preço/fundamentos) não carrega sinal por si só; o valor da tese do ADFS
parece estar no *processamento* da atenção, não na atenção bruta.

**Structured**: das 10 selecionadas, 8 giram em torno de **atenção pura do
Trends** — aceleração de `trends_ticker`, picos/breakouts de busca,
contágio setorial via `trends_setor`, correlação com VIX/termos de crise. Só
2 combinam atenção com outra fonte de dado (fundamentos, no caso da
melhor, id=23). Isso é consistente com o prompt fixo do Structured Prompting
sempre ancorar a instrução em "atenção antecipando deslocamento de fluxo" —
o modelo converge repetidamente pra variações do mesmo tipo de ideia.

**DSPy**: mais diverso — leverage×câmbio (melhor da rodada), P/L como proxy
de "duration" implícita, atenção macro ao dólar segmentada por setor,
contágio setorial "ainda não localizado", regime via VIX, atenção limitada
aplicada a surpresa de ROE, divergência setor-vs-macro, interação atenção
anormal×momentum, migração de atenção notícia→negociação, e fundamento×
liquidez defasada. Só 1 das 10 é puramente sobre atenção pura — o resto
combina atenção com fundamentos, câmbio, VIX ou volume. Isso bate com o
que já vimos: a instrução que o MIPRO convergiu explicitamente pedia pra
"combinar sinais" e evitar "features de uma coluna só" (ver instrução
otimizada em `dspy_pipeline.py`/checkpoint) — parece ter empurrado o modelo
pra canais econômicos mais variados, não só atenção isolada.

**Combined**: união dos dois Top-10 — herda a diversidade do DSPy e a
concentração em atenção do Structured. Estatisticamente fica no meio dos
dois (IC e Sharpe médios entre Structured e DSPy), o que é esperado sendo
uma união simples sem re-ranquear.

## O que isso sugere pra Etapa 3 (sem tirar conclusão definitiva)

- DSPy teve Sharpe médio quase 2x maior que Structured nesta janela de
  descoberta, e mais diversidade de canais econômicos — mas são só 10
  candidatas de cada, população pequena pra afirmar que a rota é
  estruturalmente melhor.
- O Momentum clássico (Baseline) compete de igual pra igual com o melhor do
  Structured — vale conferir na Etapa 3 se as features sintetizadas
  agregam poder preditivo *incremental* sobre os fatores clássicos, ou se
  são redundantes com eles (correlação entre Momentum e as features de
  atenção não foi testada explicitamente entre configs, só dentro de cada
  rota).
- Esses números são só filtro de feature individual — a palavra final é o
  desempenho dos modelos (RF/XGBoost/LSTM/GRU) treinados com cada config,
  avaliados point-in-time e só então conferidos contra a janela de
  avaliação (2022-2024).
