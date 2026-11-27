# Regra de escala do Trends e variabilidade entre rodadas (v6)

Gerado por `analises/features_escala/rodar.py` a partir de `mega_brain/candidates/manifest_v3.jsonl`. Candidata a candidata em `resultado.csv`.

## Candidatas que passam na regra de escala

| Rota | Aceitas | Passam na regra | Excluídas do ranking |
|---|---|---|---|
| Structured | 60 | 38 | 22 |
| DSPy | 60 | 46 | 14 |
| Total | 120 | 84 | 36 |

As 36 excluídas usam o Trends no código (todas). Ids: Structured [5, 6, 7, 9, 11, 13, 14, 17, 18, 19, 25, 26, 30, 31, 65, 66, 67, 70, 76, 83, 86, 92]; DSPy [38, 39, 62, 95, 96, 98, 101, 103, 106, 108, 109, 112, 121, 123].

## Variabilidade entre rodadas

| Rota | Top-10 da 1ª rodada (ids) | Top-10 da 2ª rodada (ids) | Similaridade (até 2021, só membros) | Similaridade (todas as datas e linhas) |
|---|---|---|---|---|
| Structured | [34, 12, 21, 8, 15, 29, 27, 24, 20, 22] | [78, 75, 85, 71, 73, 79, 81, 69, 94, 82] | 0,2322 | 0,2379 |
| DSPy | [41, 64, 59, 55, 45, 35, 50, 44, 36, 46] | [116, 102, 113, 107, 114, 100, 124, 117, 99, 115] | 0,1495 | 0,1277 |

Similaridade = média, sobre as dez features da 1ª rodada, da maior |correlação de Pearson| com alguma das dez da 2ª. A primeira coluna é o recorte do texto; a segunda é a de `mega_brain/candidates/consolidacao_v3.md`. O Top-10 final refeito aqui (as duas rodadas juntas) é igual ao oficial nas duas rotas.
