# Comparação de modelos na validação (2016–2021)

Hiperparâmetros tunados de cada modelo. t de Newey-West do IC médio contra zero. Amostra comum = mesmos ativos-mês nos 4 modelos.

| config | modelo | escolhido | IC (própria) | t (própria) | meses (própria) | linhas (própria) | IC (comum) | t (comum) | p (comum) | meses (comum) | linhas (comum) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | random_forest | sim | +0,0132 | +0,4879 | 72 | 4777 | +0,0140 | +0,5274 | 0,5979 | 72 | 4686 |
| baseline | xgboost |  | +0,0073 | +0,2989 | 72 | 4777 | +0,0089 | +0,3663 | 0,7141 | 72 | 4686 |
| baseline | lstm |  | +0,0021 | +0,0766 | 72 | 4686 | +0,0021 | +0,0766 | 0,9389 | 72 | 4686 |
| baseline | gru |  | -0,0059 | -0,2415 | 72 | 4686 | -0,0059 | -0,2415 | 0,8092 | 72 | 4686 |
| structured | random_forest |  | -0,0155 | -0,7903 | 72 | 3250 | -0,0198 | -1,0213 | 0,3071 | 72 | 2972 |
| structured | xgboost |  | -0,0067 | -0,3178 | 72 | 3250 | -0,0118 | -0,5954 | 0,5516 | 72 | 2972 |
| structured | lstm |  | -0,0233 | -0,9955 | 72 | 2972 | -0,0233 | -0,9955 | 0,3195 | 72 | 2972 |
| structured | gru | sim | -0,0046 | -0,2017 | 72 | 2972 | -0,0046 | -0,2017 | 0,8401 | 72 | 2972 |
| dspy | random_forest |  | -0,0382 | -2,0177 | 72 | 3232 | -0,0444 | -1,9420 | 0,0521 | 72 | 2959 |
| dspy | xgboost |  | -0,0064 | -0,3861 | 72 | 3232 | -0,0146 | -0,7910 | 0,4290 | 72 | 2959 |
| dspy | lstm |  | -0,0241 | -1,0496 | 72 | 2959 | -0,0241 | -1,0496 | 0,2939 | 72 | 2959 |
| dspy | gru | sim | +0,0024 | +0,1166 | 72 | 2959 | +0,0024 | +0,1166 | 0,9071 | 72 | 2959 |
| combined | random_forest |  | -0,0378 | -1,8874 | 72 | 3222 | -0,0404 | -1,8149 | 0,0695 | 72 | 2949 |
| combined | xgboost | sim | +0,0129 | +0,5792 | 72 | 3222 | +0,0091 | +0,3817 | 0,7027 | 72 | 2949 |
| combined | lstm |  | -0,0204 | -0,7554 | 72 | 2949 | -0,0204 | -0,7554 | 0,4500 | 72 | 2949 |
| combined | gru |  | -0,0094 | -0,4033 | 72 | 2949 | -0,0094 | -0,4033 | 0,6867 | 72 | 2949 |
