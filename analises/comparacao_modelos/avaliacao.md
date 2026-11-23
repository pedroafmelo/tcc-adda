# IC dos modelos escolhidos na avaliação

Configuração congelada (v6; versões anteriores em subpastas). t de Newey-West do IC médio contra zero.

| config | modelo | IC (2022–mai/26) | t | p | meses | IC (holdout 2025–26) | t (holdout) | p (holdout) | meses (holdout) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | random_forest | +0,0447 | +1,6829 | 0,0924 | 53 | +0,0084 | +0,3403 | 0,7336 | 17 |
| structured | gru | +0,0209 | +0,9046 | 0,3657 | 53 | +0,0666 | +3,2697 | 0,0011 | 17 |
| dspy | gru | -0,0068 | -0,2937 | 0,7690 | 53 | +0,0158 | +0,3554 | 0,7223 | 17 |
| combined | xgboost | -0,0054 | -0,2628 | 0,7927 | 53 | +0,0424 | +1,7557 | 0,0791 | 17 |
