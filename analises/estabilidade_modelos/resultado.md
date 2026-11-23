# Estabilidade dos modelos — diagnóstico (não muda a configuração congelada)

Gerado por `rodar.py`. Combined v5, features e hiperparâmetros congelados; validação = walk-forward
2016–2021 (janela da seleção), avaliação = 2022-01..2026-05. Sementes: 42 (oficial) e 0–9.

## H1a — a rede sai da inicialização? (avaliação, semente 42)

Correlação de Spearman média, mês a mês, entre as previsões da rede treinada e as da MESMA rede
sem treino (mesma semente). Bug da v1: 0,98.

| Config | Modelo escolhido | corr(treinada, sem treino) | IC treinada | IC sem treino |
|---|---|---|---|---|
| baseline | gru h=32, 100 ép. | -0,02 | +0,0075 | -0,0004 |
| structured | lstm h=16, 10 ép. | 0,39 | +0,0176 | +0,0103 |
| dspy | lstm h=8, 10 ép. | 0,41 | +0,0119 | -0,0117 |
| combined | gru h=8, 10 ép. | 0,47 | -0,0054 | +0,0301 |

## H1b — curva por época (GRU da Combined, h=8, lr 1e-3, lote 256; validação 2016–2021, semente 42)

| Épocas | R² no treino | IC validação | t (NW) | R² fora da amostra | nota (IC + Sharpe) |
|---|---|---|---|---|---|
| 0 | -1198,82% | +0,0293 | +1,13 | -1412,37% | +0,577 |
| 1 | -850,00% | +0,0303 | +1,19 | -1041,47% | +0,577 |
| 2 | -593,16% | +0,0323 | +1,31 | -762,73% | +0,572 |
| 5 | -216,73% | +0,0314 | +1,41 | -326,24% | +0,545 |
| 10 | -71,02% | +0,0200 | +1,10 | -127,29% | +0,421 |
| 20 | -22,44% | +0,0015 | +0,08 | -57,76% | -0,084 |
| 50 | +1,49% | -0,0255 | -1,53 | -27,93% | -0,826 |

## H1c/H3 — variação por semente (11 sementes)

`ep. do IC` = erro-padrão Newey-West do IC médio de UMA rodada (só pelo número de meses).
`corr sementes` = correlação média das previsões entre pares de sementes.

| Janela | Modelo | IC sem. 42 | IC médio ± desvio | mín.–máx. | IC > 0 | ep. do IC | nota média ± desvio | corr sementes | corr c/ sem treino |
|---|---|---|---|---|---|---|---|---|---|
| validacao | gru | +0,0200 | -0,0077 ± 0,0238 | -0,0412 a +0,0217 | 4/11 | 0,0233 | -0,211 ± 0,586 | 0,01 | — |
| validacao | lstm | -0,0133 | -0,0148 ± 0,0239 | -0,0512 a +0,0297 | 3/11 | 0,0217 | -0,455 ± 0,421 | 0,15 | — |
| validacao | random_forest | -0,0524 | -0,0604 ± 0,0047 | -0,0668 a -0,0524 | 0/11 | 0,0221 | -0,752 ± 0,079 | 0,91 | — |
| validacao | xgboost | +0,0071 | -0,0019 ± 0,0114 | -0,0249 a +0,0089 | 7/11 | 0,0211 | -0,321 ± 0,208 | 0,74 | — |
| avaliacao | gru | -0,0054 | +0,0061 ± 0,0205 | -0,0225 a +0,0369 | 6/11 | 0,0180 | +0,190 ± 0,533 | 0,01 | 0,41 |
| avaliacao | random_forest | -0,0041 | +0,0006 ± 0,0044 | -0,0054 a +0,0069 | 6/11 | 0,0213 | -0,408 ± 0,102 | 0,90 | — |
| avaliacao | xgboost | -0,0028 | -0,0076 ± 0,0074 | -0,0193 a +0,0023 | 2/11 | 0,0202 | -0,281 ± 0,189 | 0,72 | — |

## H2 — alternativas triviais e ensemble de sementes (sem semente)

Ensemble = média das previsões das sementes 0–9. Composto = soma das features em z-score com o sinal do treino.

| Janela | Modelo | IC | t (NW) | Sharpe L/S | R² fora da amostra | linhas |
|---|---|---|---|---|---|---|
| validacao | media_treino | — | — | — | -0,10% | 3222 |
| validacao | ols | -0,0209 | -1,10 | -0,547 | -2,47% | 3222 |
| validacao | composto | -0,0424 | -2,59 | -0,892 | -193640,38% | 3222 |
| validacao | gru_ensemble | -0,0140 | -0,76 | -0,473 | -10,82% | 2949 |
| validacao | random_forest_ensemble | -0,0612 | -2,83 | -0,714 | -1,87% | 3222 |
| validacao | xgboost_ensemble | -0,0030 | -0,13 | -0,356 | -12,00% | 3222 |
| avaliacao | media_treino | — | — | — | +0,08% | 3575 |
| avaliacao | ols | +0,0076 | +0,36 | +0,183 | -0,24% | 3575 |
| avaliacao | composto | +0,0323 | +1,25 | +0,187 | -267404,65% | 3575 |
| avaliacao | gru_ensemble | +0,0289 | +1,53 | +0,604 | -2,06% | 3389 |
| avaliacao | random_forest_ensemble | +0,0027 | +0,13 | -0,428 | -0,33% | 3575 |
| avaliacao | xgboost_ensemble | -0,0103 | -0,47 | -0,296 | -5,03% | 3575 |

## H4 — IC médio por ano (2016–2021 validação, 2022–2026 avaliação)

| Modelo | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gru (semente 42) | +0,110 | -0,035 | +0,043 | +0,002 | -0,021 | +0,019 | -0,023 | +0,027 | -0,067 | +0,007 | +0,075 |
| gru_ensemble | -0,084 | -0,012 | +0,006 | +0,002 | +0,003 | +0,001 | +0,035 | +0,050 | -0,011 | +0,013 | +0,099 |
| ols | -0,046 | +0,016 | -0,021 | +0,007 | -0,045 | -0,037 | +0,020 | -0,011 | -0,028 | +0,015 | +0,088 |
| composto | -0,071 | -0,020 | -0,013 | -0,038 | -0,080 | -0,034 | +0,042 | +0,031 | +0,024 | -0,013 | +0,142 |
| random_forest (semente 42) | -0,098 | -0,072 | -0,026 | -0,013 | -0,058 | -0,048 | +0,048 | -0,019 | -0,055 | -0,025 | +0,082 |
| xgboost (semente 42) | -0,060 | +0,068 | +0,053 | -0,008 | +0,033 | -0,044 | -0,047 | -0,017 | -0,036 | +0,064 | +0,058 |
| gru: média das sementes | -0,046 | -0,011 | +0,002 | -0,001 | +0,003 | +0,007 | +0,009 | +0,002 | -0,008 | +0,003 | +0,050 |
| gru: desvio entre sementes | +0,098 | +0,095 | +0,059 | +0,034 | +0,028 | +0,037 | +0,043 | +0,060 | +0,027 | +0,025 | +0,049 |
