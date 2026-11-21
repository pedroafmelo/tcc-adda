# v3 (robustez) — melhor árvore de cada configuração + views calibradas

As árvores têm IC de validação negativo nas 4 configurações -> pelo piso 0 da calibração,
as views viram o próprio prior (nenhuma informação do modelo). Funciona como referência
"Black-Litterman sem informação" por configuração; a diferença entre configurações vem só
de quais ativos têm previsão (ativos sem view ganham mais incerteza no Σ posterior).
