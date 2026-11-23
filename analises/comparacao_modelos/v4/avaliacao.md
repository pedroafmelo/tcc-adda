# IC dos modelos escolhidos na avaliação

Configuração congelada (v4). t de Newey-West do IC médio contra zero.

| config | modelo | IC (2022–mai/26) | t | p | meses | IC (holdout 2025–26) | t (holdout) | p (holdout) | meses (holdout) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | lstm | -0,0214 | -1,0994 | 0,2716 | 53 | -0,0588 | -2,2299 | 0,0258 | 17 |
| structured | gru | -0,0099 | -0,5232 | 0,6008 | 53 | +0,0103 | +0,3508 | 0,7257 | 17 |
| dspy | lstm | +0,0061 | +0,2730 | 0,7849 | 53 | +0,0265 | +0,7080 | 0,4789 | 17 |
| combined | lstm | +0,0238 | +1,3258 | 0,1849 | 53 | +0,0104 | +0,5518 | 0,5811 | 17 |
