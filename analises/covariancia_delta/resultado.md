# Covariância e δ do Black-Litterman por mês (v6, 2022-01 a 2026-05, 53 meses)

Gerado por `analises/covariancia_delta/rodar.py` com as funções de `alocacao/covariancia.py`. Mês a mês em `resultado.csv`.

- **Universo investível:** de 79 (2026-04) a 87 (2023-12), média 84.
- **Intensidade de Ledoit-Wolf (a_t):** de 0,1326 (2025-09) a 0,2093 (2022-02), média 0,1747. Estimada nos últimos 60 meses, com os ativos sem retorno faltante na janela (de 64 (2022-01) a 75 (2025-04), média 71).
- **δ implícito no Ibovespa:** de -0,6165 (2023-04) a -0,1685 (2026-03), média -0,4367. Negativo em 53 de 53 meses; a contingência (δ = 2,5) entrou em 53.
- **Correlação par a par antes da correção:** de 11 (2026-04) a 18 (2023-09), média 15 autovalores abaixo do piso (0.0001); a projeção foi acionada em 53 de 53 meses. Menor autovalor da Σ final (depois da projeção e do encolhimento): 6.10e-04.
