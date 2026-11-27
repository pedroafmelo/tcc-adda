# Early stopping das redes finalistas na seleção da v6

Repontuação da seleção (10 sementes), teste em 2016–2021; até 100 épocas, paciência 5, validação interna = últimos 24 meses de rótulo do treino.
Observações = sequências de 12 meses (ativo-mês com alvo). E* e passos: mediana (mín.–máx.) das 10 sementes.
Passos = E* × ⌈n interno / lote⌉, todos dados no retreino com o treino inteiro.

## Structured (GRU, h = 16, lr 0,003, lote 64)

| Bloco (ano de teste) | Obs. de treino | Treino interno | Validação interna | Lote | E* | Passos no retreino |
|---|---|---|---|---|---|---|
| 2016 | 1.516 | 721 | 795 | 64 | 2 (1–4) | 24 (12–48) |
| 2017 | 1.893 | 1.140 | 753 | 64 | 1 (1–2) | 18 (18–36) |
| 2018 | 2.297 | 1.516 | 781 | 64 | 1 (1–2) | 24 (24–48) |
| 2019 | 2.748 | 1.893 | 855 | 64 | 1 (1–2) | 30 (30–60) |
| 2020 | 3.213 | 2.297 | 916 | 64 | 1 (1–2) | 36 (36–72) |
| 2021 | 3.781 | 2.748 | 1.033 | 64 | 3,5 (2–6) | 150,5 (86–258) |

E* em todas as 60 combinações: mediana 1, de 1 a 6; 59 de 60 com E* <= 5.

## DSPy (GRU, h = 8, lr 0,003, lote 64)

| Bloco (ano de teste) | Obs. de treino | Treino interno | Validação interna | Lote | E* | Passos no retreino |
|---|---|---|---|---|---|---|
| 2016 | 1.519 | 724 | 795 | 64 | 2,5 (1–4) | 30 (12–48) |
| 2017 | 1.892 | 1.143 | 749 | 64 | 2 (1–4) | 36 (18–72) |
| 2018 | 2.290 | 1.519 | 771 | 64 | 2 (1–2) | 48 (24–48) |
| 2019 | 2.740 | 1.892 | 848 | 64 | 3 (2–6) | 90 (60–180) |
| 2020 | 3.207 | 2.290 | 917 | 64 | 2,5 (2–8) | 90 (72–288) |
| 2021 | 3.771 | 2.740 | 1.031 | 64 | 4 (1–8) | 172 (43–344) |

E* em todas as 60 combinações: mediana 3, de 1 a 8; 57 de 60 com E* <= 5.
