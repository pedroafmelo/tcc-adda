# v1 — redes recorrentes sem treino efetivo (views cruas)

Primeira avaliação única da configuração congelada (2026-11-21). Depois descobriu-se
que `modelagem/recorrentes.treinar_recorrente` fazia 1 passo de ajuste por época
(lote = conjunto inteiro): com 20–50 épocas, as redes LSTM/GRU quase não saíam da
inicialização aleatória (correlação 0,977 entre previsões da rede "treinada" e de uma
rede sem treino; erro de treino pior que prever a média). A seleção escolheu redes
recorrentes em todas as configurações e as views do Black-Litterman (previsões cruas)
degeneraram a carteira. Guardado só para comparação.
