# Diagnóstico da Combined v5 (não muda a configuração congelada)

Features (Top-10 v4 x v5) x modelo (hiperparâmetros escolhidos na v4 x na v5), 11 sementes de treino (42 = a oficial, mais 0–9).
Carteira BL com regime e o mesmo IC de calibração para todos (0,0200). 

| Features | Modelo | IC semente 42 | IC médio (média ± desvio nas sementes) | sementes com IC > 0 | Acum. líquido (média; mín.–máx.) |
|---|---|---|---|---|---|
| v4 | LSTM da v4 | +0,0238 | -0,0027 ± 0,0252 | 6/11 | +24,4% (+8,9% a +49,3%) |
| v4 | GRU da v5 | -0,0184 | +0,0075 ± 0,0157 | 7/11 | +32,0% (+23,8% a +42,1%) |
| v5 | LSTM da v4 | +0,0329 | -0,0066 ± 0,0277 | 4/11 | +24,1% (+4,9% a +63,1%) |
| v5 | GRU da v5 | -0,0054 | +0,0061 ± 0,0205 | 6/11 | +32,4% (+15,3% a +56,6%) |
