# Regime com K = 3 versus K = 2 (oficial)

Mesmas 8 variáveis do regime oficial; treino 03/2010–12/2021; hiperparâmetros oficiais λ = 5, max_feats = 4.

| K | Estado | Meses no treino | Retorno médio do Ibov no estado | Desvio | Meses na avaliação (2022–mai/26) |
|---|---|---|---|---|---|
| K = 2 | 0 | 120 | +0,66% | 5,48% | 43 |
| K = 2 | 1 | 22 | -0,21% | 10,04% | 10 |
| K = 2 | transições no treino: 6 | | | | |
| K = 3 | 0 | 92 | +0,92% | 5,21% | 35 |
| K = 3 | 1 | 35 | +0,40% | 6,87% | 14 |
| K = 3 | 2 | 15 | -1,58% | 10,52% | 4 |
| K = 3 | transições no treino: 8 | | | | |

## Estados na avaliação (decodificação online)

- K = 2: 0: 01/2022–01/2022; 1: 02/2022–02/2022; 0: 03/2022–03/2022; 1: 04/2022–12/2022; 0: 01/2023–05/2026
- K = 3: 1: 01/2022–07/2022; 2: 08/2022–11/2022; 1: 12/2022–06/2023; 0: 07/2023–05/2026

## Grade K = 3 (treino): 30 de 35 combinações com persistência ≥ 3 meses

Detalhe em `grade_k3.csv` (persistência média, separação, transições).
