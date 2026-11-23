# Causa raiz — só dados até 2021 (não muda a esteira)

Gerado por `causa_raiz.py`. Validação = walk-forward 2016–2021, GRU da Combined (h=8, lr 1e-3, lote 256),
11 sementes (42 e 0–9). Única mudança testada: o alvo de treino (bruto x z-score dentro do mês).

## T1 — escala do alvo

| Alvo no treino | Épocas | R² treino (média) | IC médio ± desvio | IC > 0 | nota média ± desvio | corr sementes | corr c/ sem treino | IC ensemble (t) |
|---|---|---|---|---|---|---|---|---|
| bruto | 10 | -82,56% | -0,0077 ± 0,0238 | 4/11 | -0,211 ± 0,586 | 0,01 | 0,68 | -0,0140 (-0,76) |
| bruto | 50 | +2,36% | -0,0149 ± 0,0185 | 3/11 | -0,390 ± 0,309 | 0,13 | 0,25 | -0,0138 (-0,52) |
| z_mes | 10 | +0,24% | -0,0098 ± 0,0224 | 5/11 | -0,283 ± 0,489 | 0,16 | 0,77 | -0,0212 (-0,94) |
| z_mes | 50 | +7,63% | -0,0228 ± 0,0170 | 1/11 | -0,570 ± 0,207 | 0,48 | 0,23 | -0,0222 (-0,75) |

## T2 — IC de cada feature da Combined por período

`IC manifest` = IC da descoberta gravado na geração (deve bater com 2019–2021). 2022–2026 é só descritivo.

| id | rota | IC manifest | 2010–2015 | 2016–2018 | 2019–2021 | 2022–2026 | 2010–2018 → 2019–2021 |
|---|---|---|---|---|---|---|---|
| 78 | structured | +0,0527 | -0,0072 | +0,0321 | +0,0527 | +0,0668 | mantém |
| 75 | structured | +0,0204 | +0,0001 | +0,0157 | +0,0204 | +0,0029 | mantém |
| 85 | structured | +0,0325 | -0,0423 | -0,0007 | +0,0325 | -0,0152 | inverte |
| 34 | structured | +0,0100 | +0,0620 | -0,0472 | +0,0100 | -0,0287 | mantém |
| 71 | structured | +0,0284 | -0,0211 | +0,0028 | +0,0284 | +0,0558 | inverte |
| 12 | structured | +0,0444 | +0,0344 | +0,0209 | +0,0444 | -0,0248 | mantém |
| 73 | structured | +0,0148 | -0,0071 | +0,0449 | +0,0148 | +0,0083 | mantém |
| 79 | structured | +0,0234 | -0,0096 | -0,0140 | +0,0234 | -0,0260 | inverte |
| 81 | structured | +0,0556 | +0,0320 | -0,0322 | +0,0556 | +0,0178 | inverte |
| 69 | structured | +0,0124 | -0,0243 | -0,0081 | +0,0124 | -0,0293 | inverte |
| 41 | dspy | +0,0543 | -0,0008 | -0,0142 | +0,0543 | -0,0063 | inverte |
| 64 | dspy | +0,0760 | -0,0375 | -0,0151 | +0,0760 | -0,0041 | inverte |
| 59 | dspy | +0,0162 | -0,0284 | +0,0170 | +0,0162 | +0,0039 | inverte |
| 55 | dspy | +0,0228 | -0,0716 | +0,0165 | +0,0228 | -0,0538 | inverte |
| 45 | dspy | -0,0131 | +0,0042 | -0,0073 | -0,0131 | -0,0108 | mantém |
| 35 | dspy | +0,0100 | -0,0169 | -0,0030 | +0,0100 | +0,0112 | inverte |
| 50 | dspy | +0,0179 | -0,0062 | -0,0004 | +0,0179 | +0,0191 | inverte |
| 44 | dspy | -0,0118 | -0,0252 | +0,0296 | -0,0118 | +0,0106 | inverte |
| 116 | dspy | +0,0212 | -0,0426 | +0,0287 | +0,0212 | +0,0334 | inverte |
| 36 | dspy | +0,0270 | +0,0097 | -0,0045 | +0,0270 | +0,0140 | mantém |
