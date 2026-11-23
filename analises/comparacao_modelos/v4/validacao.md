# Comparação de modelos na validação (2016–2021)

Hiperparâmetros tunados de cada modelo. t de Newey-West do IC médio contra zero. Amostra comum = mesmos ativos-mês nos 4 modelos.

| config | modelo | escolhido | IC (própria) | t (própria) | meses (própria) | linhas (própria) | IC (comum) | t (comum) | p (comum) | meses (comum) | linhas (comum) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | random_forest |  | -0,0170 | -0,6516 | 72 | 4777 | -0,0158 | -0,6136 | 0,5395 | 72 | 4686 |
| baseline | xgboost |  | -0,0228 | -0,9629 | 72 | 4777 | -0,0217 | -0,9373 | 0,3486 | 72 | 4686 |
| baseline | lstm | sim | +0,0036 | +0,1566 | 72 | 4686 | +0,0036 | +0,1566 | 0,8755 | 72 | 4686 |
| baseline | gru |  | -0,0103 | -0,5264 | 72 | 4686 | -0,0103 | -0,5264 | 0,5986 | 72 | 4686 |
| structured | random_forest |  | -0,0148 | -0,7516 | 72 | 3279 | -0,0121 | -0,6235 | 0,5329 | 72 | 3019 |
| structured | xgboost |  | -0,0004 | -0,0275 | 72 | 3279 | +0,0049 | +0,2630 | 0,7926 | 72 | 3019 |
| structured | lstm |  | +0,0149 | +0,7603 | 72 | 3019 | +0,0149 | +0,7603 | 0,4471 | 72 | 3019 |
| structured | gru | sim | +0,0251 | +1,7636 | 72 | 3019 | +0,0251 | +1,7636 | 0,0778 | 72 | 3019 |
| dspy | random_forest |  | -0,0483 | -2,2216 | 72 | 3592 | -0,0513 | -2,2470 | 0,0246 | 72 | 3393 |
| dspy | xgboost |  | +0,0004 | +0,0180 | 72 | 3592 | -0,0026 | -0,1123 | 0,9106 | 72 | 3393 |
| dspy | lstm | sim | +0,0005 | +0,0296 | 72 | 3393 | +0,0005 | +0,0296 | 0,9764 | 72 | 3393 |
| dspy | gru |  | +0,0145 | +0,6032 | 72 | 3393 | +0,0145 | +0,6032 | 0,5464 | 72 | 3393 |
| combined | random_forest |  | -0,0469 | -2,1444 | 72 | 3222 | -0,0530 | -2,3645 | 0,0181 | 72 | 2949 |
| combined | xgboost |  | -0,0130 | -0,7947 | 72 | 3222 | -0,0169 | -0,9974 | 0,3186 | 72 | 2949 |
| combined | lstm | sim | +0,0153 | +0,6744 | 72 | 2949 | +0,0153 | +0,6744 | 0,5000 | 72 | 2949 |
| combined | gru |  | +0,0050 | +0,2416 | 72 | 2949 | +0,0050 | +0,2416 | 0,8091 | 72 | 2949 |
