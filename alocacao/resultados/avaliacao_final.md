# Avaliação final — configuração congelada (v7)

Janela de avaliação: jan/2022–mai/2026 (53 meses). Holdout reportado à parte: jan/2025–mai/2026.
Nenhuma escolha de features, modelo, g ou teto usou essas janelas; as correções de método
(calibração das views, correções do Black-Litterman) vieram depois de ver a v1 e a regra de invariância à escala do SVI depois de ver a v4 e o método de treino e seleção dos modelos (v6) depois de ver a v5 — ver
`alocacao/resultados/versoes/` e as limitações abaixo. Custo: 20 bps por perna.

## Configuração congelada

| Config | Modelo | Hiperparâmetros | IC de validação (2016–2021) |
|---|---|---|---|
| baseline | random_forest | {'n_estimators': 300, 'max_depth': 3, 'min_samples_leaf': 10} | +0,0132 |
| structured | gru | {'hidden_size': 16, 'taxa_aprendizado': 0.003, 'tamanho_lote': 64} | -0,0046 (≤ 0: sem views) |
| dspy | gru | {'hidden_size': 8, 'taxa_aprendizado': 0.003, 'tamanho_lote': 64} | +0,0024 |
| combined | xgboost | {'max_depth': 4, 'learning_rate': 0.1, 'n_estimators': 300} | +0,0129 |

Features (Top-10 por rota): `mega_brain/candidates/consolidacao_v3.md`.

## Qualidade das previsões (IC médio)

| Config | Janela toda | Holdout 2025–26 |
|---|---|---|
| baseline | +0,0447 | +0,0084 |
| structured | +0,0209 | +0,0666 |
| dspy | -0,0068 | +0,0158 |
| combined | -0,0054 | +0,0424 |

## Carteiras (com regime)

| Estratégia | Acum. bruto | Acum. líquido | Sharpe líq. | Máx. drawdown | Turnover | Holdout bruto |
|---|---|---|---|---|---|---|
| BL baseline | +65,2% | +58,1% | -0,03 | -14,5% | 0,21 | +36,3% |
| BL structured | +61,3% | +58,8% | -0,01 | -17,0% | 0,07 | +37,1% |
| BL dspy | +63,2% | +59,5% | -0,00 | -17,2% | 0,11 | +37,7% |
| BL combined | +49,5% | +38,9% | -0,17 | -16,8% | 0,35 | +36,0% |
| **BL sem views (referência)** | +61,3% | +58,8% | -0,01 | -17,0% | 0,07 | +37,1% |
| Ibovespa | +53,4% | — | — | -17,9% | — | +36,4% |

## Histórico das versões (BL Combined, com regime)

| Versão | O que mudou | Acum. bruto | Acum. líquido |
|---|---|---|---|
| v1 | redes sem treino efetivo, views cruas | -33,2% | -40,8% |
| v2 | treino corrigido, views cruas | +9,8% | -4,6% |
| v3 | + views calibradas | +52,7% | +35,9% |
| v4 | + Black-Litterman corrigido | +62,3% | +50,1% |
| v5 | + só features invariantes à escala do SVI | +34,5% | +24,8% |
| v6 | + alvo z, early stopping, seleção com sementes, ensemble de 10 | +46,5% | +35,1% |
| v7 | + volatilidade residual nas views (Grinold e Kahn) (final) | +49,5% | +38,9% |

## Limitações a declarar

- A janela de avaliação (inclusive o holdout) foi vista na v1, antes da calibração das views e das correções do BL; as correções foram escolhidas por propriedades teóricas ("sem views = mercado", rede supera chutar a média), não por retorno, e todas as versões são reportadas.
- Seleção de modelo: árvores 18 pontos de grade, redes 12 (épocas pelo early stopping); nota dominada pelo Sharpe; o IC que calibra as views é o do ensemble de 10 sementes na validação 2016–2021, onde o modelo foi escolhido, e nas configs da LLM sobrepõe a janela de descoberta (2019–2021).
- O método da v6 (alvo z do mês, early stopping, seleção com 3 sementes, ensemble de 10) foi decidido depois de ver a v5 em 2022+, com diagnóstico que também olhou 2022+ (`analises/estabilidade_modelos/`); a v6 é a oficial qualquer que fosse o resultado e a v5 é reportada como configuração inicial.
- A volatilidade residual nas views de Grinold e Kahn (v7, como no livro; a v6 usava a total) foi adotada depois de ver as duas na janela de avaliação (análise de sensibilidade); mesmos modelos da v6 e a v6 é reportada.
- Variância da LLM entre rodadas (similaridade 0,24 (Structured) / 0,13 (DSPy) entre os Top-10 das rodadas).
- Escala do Trends: só entram features invariantes à normalização do Google (regra adotada depois de ver a v4, decidida antes de rodar a v5; Top-10 refeito do mesmo pool); o ruído entre coletas (correlação 0,94–0,998) permanece.
- Ação que sai da bolsa enquanto membro perde o último retorno; custo do 1º mês não cobrado; giro calculado sobre pesos-alvo (sem drift).
