# Tamanho da amostra dos modelos de previsão (v6)

Gerado por `analises/amostra_modelos/rodar.py`. Mês a mês em `membros_por_mes.csv`; bloco a bloco em `blocos.csv`.

## Membros do índice por mês

| Janela | Meses | Mínimo | Máximo | Mediana | Média |
|---|---|---|---|---|---|
| Painel (jan/2010 a mai/2026) | 197 | 58 (09/2016) | 93 (12/2021) | 70,0 | 73,3 |
| 2010 a 2015 | 72 | 61 (12/2015) | 73 (08/2013) | 68,0 | 68,3 |
| Validação (2016 a 2021) | 72 | 58 (09/2016) | 93 (12/2021) | 65,5 | 68,6 |
| Avaliação (jan/2022 a mai/2026) | 53 | 79 (04/2026) | 92 (01/2022) | 86,0 | 86,6 |

No painel todo, 98 dos 197 meses têm menos de 70 membros e 13 têm mais de 90.

## Ativos-mês descartados por feature incompleta

Linhas com alvo = membros do índice no mês com retorno do mês seguinte. O preenchimento repete o último valor do próprio ativo, sem limite de meses.

| Configuração | Linhas com alvo | Completas sem preencher | Completas com o preenchimento | Descartadas |
|---|---|---|---|---|
| baseline | 14518 | 12359 | 13218 | 1300 (9,0%) |
| structured | 14518 | 6049 | 8922 | 5596 (38,5%) |
| dspy | 14518 | 7007 | 8910 | 5608 (38,6%) |
| combined | 14518 | 5466 | 8860 | 5658 (39,0%) |

## Redução da amostra das redes em relação às árvores

As redes exigem 12 meses completos de todas as features. Faixa entre os blocos anuais de cada janela.

| Configuração | Janela | Redução no treino, por bloco | Redução no teste, por bloco |
|---|---|---|---|
| baseline | validação | de 10,9% a 19,6% | de 0,4% a 3,3% |
| baseline | avaliação | de 7,4% a 9,9% | de 0,0% a 5,1% |
| structured | validação | de 15,7% a 24,5% | de 6,9% a 10,0% |
| structured | avaliação | de 10,6% a 14,6% | de 1,7% a 5,9% |
| dspy | validação | de 15,8% a 24,4% | de 6,2% a 10,4% |
| dspy | avaliação | de 10,9% a 14,5% | de 3,8% a 7,7% |
| combined | validação | de 15,7% a 24,5% | de 6,8% a 10,0% |
| combined | avaliação | de 11,0% a 14,6% | de 3,7% a 7,7% |

## Número efetivo de ativos por mês

| Configuração | Janela | Meses | Árvores: linhas de teste | Árvores: ativos por mês | Redes: linhas de teste | Redes: ativos por mês | Redução no teste |
|---|---|---|---|---|---|---|---|
| baseline | validação | 72 | 4777 | 66,3 | 4686 | 65,1 | 1,9% |
| baseline | avaliação | 53 | 4462 | 84,2 | 4373 | 82,5 | 2,0% |
| structured | validação | 72 | 3250 | 45,1 | 2972 | 41,3 | 8,6% |
| structured | avaliação | 53 | 3597 | 67,9 | 3441 | 64,9 | 4,3% |
| dspy | validação | 72 | 3232 | 44,9 | 2959 | 41,1 | 8,4% |
| dspy | avaliação | 53 | 3601 | 67,9 | 3415 | 64,4 | 5,2% |
| combined | validação | 72 | 3222 | 44,8 | 2949 | 41,0 | 8,5% |
| combined | avaliação | 53 | 3575 | 67,5 | 3389 | 63,9 | 5,2% |
