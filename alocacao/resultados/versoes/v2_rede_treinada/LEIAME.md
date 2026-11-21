# v2 — redes recorrentes com treino corrigido (views cruas)

Treino em mini-lotes (batch size na grade), épocas {10, 30, 100}. Seleção refeita com a
mesma regra (validação 2016–2021): baseline LSTM, structured GRU, dspy LSTM, combined LSTM.
Views = previsão crua do modelo. Isola o efeito do bug de sub-treino (comparar com v1).
