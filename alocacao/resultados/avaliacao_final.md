# Avaliação final — configuração congelada (v4)

Janela de avaliação: jan/2022–mai/2026 (53 meses). Holdout reportado à parte: jan/2025–mai/2026.
Nenhuma escolha de features, modelo, g ou teto usou essas janelas; as correções de método
(calibração das views, correções do Black-Litterman) vieram depois de ver a v1 — ver
`alocacao/resultados/versoes/` e as limitações abaixo. Custo: 20 bps por perna.

## Configuração congelada

| Config | Modelo | Hiperparâmetros | IC de validação (2016–2021) |
|---|---|---|---|
| baseline | lstm | {'hidden_size': 16, 'taxa_aprendizado': 0.001, 'epocas': 100, 'tamanho_lote': 256} | +0,0036 |
| structured | gru | {'hidden_size': 8, 'taxa_aprendizado': 0.001, 'epocas': 10, 'tamanho_lote': 256} | +0,0251 |
| dspy | lstm | {'hidden_size': 32, 'taxa_aprendizado': 0.003, 'epocas': 100, 'tamanho_lote': 64} | +0,0005 |
| combined | lstm | {'hidden_size': 8, 'taxa_aprendizado': 0.001, 'epocas': 10, 'tamanho_lote': 256} | +0,0153 |

Features (Top-10 por rota): `mega_brain/candidates/consolidacao_v3.md`.

## Qualidade das previsões (IC médio)

| Config | Janela toda | Holdout 2025–26 |
|---|---|---|
| baseline | -0,0214 | -0,0588 |
| structured | -0,0099 | +0,0103 |
| dspy | +0,0061 | +0,0265 |
| combined | +0,0238 | +0,0104 |

## Carteiras (com regime)

| Estratégia | Acum. bruto | Acum. líquido | Sharpe líq. | Máx. drawdown | Turnover | Holdout bruto |
|---|---|---|---|---|---|---|
| BL baseline | +49,5% | +46,1% | -0,12 | -17,1% | 0,11 | +29,0% |
| BL structured | +41,9% | +31,3% | -0,25 | -19,1% | 0,38 | +37,7% |
| BL dspy | +61,5% | +58,5% | -0,01 | -17,0% | 0,09 | +37,7% |
| BL combined | +62,3% | +50,1% | -0,09 | -12,9% | 0,38 | +32,6% |
| **BL sem views (referência)** | +61,3% | +58,8% | -0,01 | -17,0% | 0,07 | +37,1% |
| Ibovespa | +53,4% | — | — | -17,9% | — | +36,4% |

## Histórico das versões (BL Combined, com regime)

| Versão | O que mudou | Acum. bruto | Acum. líquido |
|---|---|---|---|
| v1 | redes sem treino efetivo, views cruas | -33,2% | -40,8% |
| v2 | treino corrigido, views cruas | +9,8% | -4,6% |
| v3 | + views calibradas | +52,7% | +35,9% |
| v4 | + Black-Litterman corrigido (final) | +62,3% | +50,1% |

## Limitações a declarar

- A janela de avaliação (inclusive o holdout) foi vista na v1, antes da calibração das views e das correções do BL; as correções foram escolhidas por propriedades teóricas ("sem views = mercado", rede supera chutar a média), não por retorno, e todas as versões são reportadas.
- Seleção de modelo: grades de tamanhos diferentes (árvores 18, redes 36) e nota dominada pelo Sharpe; o IC que calibra as views é o máximo da grade e, nas configs da LLM, sobrepõe a janela de descoberta (2019–2021).
- Variância da LLM entre rodadas (similaridade 0,25 / 0,10 entre os Top-10 das rodadas).
- Escala do Trends normalizada pela janela inteira da coleta (look-ahead em features de nível) e ruído entre coletas (correlação 0,94–0,998).
- Ação que sai da bolsa enquanto membro perde o último retorno; custo do 1º mês não cobrado; giro calculado sobre pesos-alvo (sem drift).
