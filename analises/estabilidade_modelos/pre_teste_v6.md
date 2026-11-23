# Pré-teste da v6 — só dados até 2021 (informativo; não muda a regra)

Gerado por `pre_teste_v6.py`. GRU da Combined (h=8, lr 1e-3, lote 256), alvo z do mês + early stopping
(até 100 épocas, paciência 5, validação interna = últimos 24 meses do treino, retreino com os mesmos passos).
Walk-forward 2016–2021 (6 folds), 11 sementes (42 e 0–9).

| Medida | v5 (10 épocas, alvo cru) | v6 (alvo z + early stopping) |
|---|---|---|
| E* (épocas escolhidas, mediana; mín.–máx.) | 10 fixo | 19 (4–52) |
| IC médio ± desvio entre sementes | -0,0077 ± 0,0238 | -0,0142 ± 0,0174 |
| Sementes com IC > 0 | 4/11 | 3/11 |
| Nota média ± desvio | -0,211 ± 0,586 | -0,376 ± 0,385 |
| Correlação entre sementes | 0,01 | 0,22 |
| Correlação com a rede sem treino | 0,68 | 0,69 |
| Ensemble de 10 (sementes 0–9): IC (t) | -0,0140 (-0,76) | -0,0231 (-0,99) |
| Ensemble de 10: nota | — | -0,514 |

Coluna v5: `causa_raiz_alvo.csv` (mesma janela, mesmas sementes).

| Semente | E* por fold (2016…2021) | IC | nota | corr. c/ sem treino |
|---|---|---|---|---|
| 42 | [25, 16, 11, 11, 11, 34] | +0,0018 | +0,103 | 0,81 |
| 0 | [26, 21, 22, 26, 19, 37] | -0,0392 | -0,877 | 0,63 |
| 1 | [15, 16, 12, 13, 20, 23] | -0,0368 | -0,619 | 0,80 |
| 2 | [20, 16, 16, 20, 15, 20] | -0,0339 | -0,921 | 0,66 |
| 3 | [29, 16, 13, 19, 13, 20] | -0,0051 | -0,701 | 0,75 |
| 4 | [23, 6, 4, 15, 17, 17] | -0,0121 | -0,489 | 0,74 |
| 5 | [52, 32, 30, 26, 26, 35] | -0,0039 | -0,197 | 0,47 |
| 6 | [29, 20, 14, 12, 13, 37] | +0,0003 | -0,306 | 0,64 |
| 7 | [39, 14, 13, 19, 12, 24] | -0,0011 | +0,220 | 0,71 |
| 8 | [23, 16, 16, 19, 19, 44] | -0,0314 | -0,347 | 0,74 |
| 9 | [34, 21, 16, 14, 15, 23] | +0,0053 | -0,003 | 0,62 |
