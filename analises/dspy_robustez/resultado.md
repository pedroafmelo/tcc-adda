# Teste de robustez da DSPy: rodada 2 com o MIPROv2 completo

Gerado por `rodar.py` (fases) e `relatorio.py`. **Não substitui a v7.** A única diferença em relação à rodada 2 oficial (21/11/2026) é a otimização MIPROv2 completa (na oficial, 7 das 10 avaliações falharam por falta de crédito na API).

## Protocolo (igual ao oficial)

- **Base de conhecimento:** a do commit `b5e5784` (a mesma do commit das rodadas, `91849e4`), copiada em `base_conhecimento_b5e5784/`: nome ADFS no schema, **sem** a seção "Invariância à escala do Google Trends" e sem a orientação sobre os zeros (incluídas depois, no commit `5ada2e1`, de 23/11/2026).
- **Validação na geração e na métrica do MIPRO:** a das rodadas oficiais (`91849e4`): sem o teste de escala, redundância contra as aceitas na amostra toda. A regra de escala do Trends entra na seleção do Top-10, como na v5/v6/v7.
- **MIPROv2:** `auto="light"`, métrica IC médio + Sharpe na descoberta (2019–2021), `anthropic/claude-sonnet-5` (max_tokens 8192, sem cache), trainset com as justificativas da Structured da rodada 2 oficial.
- **Geração:** meta de 30 aceitas, teto de 90 tentativas. Pool da DSPy = rodada 1 oficial + rodada 2 nova; Structured, Baseline, regime, janelas, dados e alocação iguais aos da v7.
- **Conferência:** antes de rodar, as 30 candidatas da rodada 2 oficial foram repontuadas com o painel de hoje e a validação oficial: diferença máxima 0 contra o manifest. Na Baseline e na Structured as features e os modelos são os oficiais (conferido); só DSPy e Combined passaram por seleção de modelo, treino e backtest.
- **MIPRO completo:** 11 avaliações com nota, nenhuma chamada com erro da API (o script aborta e não salva o programa se houver). Notas (× 100): 12.85, -16.81, -53.39, 6.76, 5.3, 68.63, -48.87, -27.77, 12.93, 32.54, 28.77.

## Custo e requisições da rodada nova

| Fase | Requisições | Tokens de entrada | Tokens de saída | Custo (litellm) |
|---|---|---|---|---|
| mipro | 45 | 706674 | 209718 | US$ 3,51 |
| geracao | 33 | 564145 | 137877 | US$ 2,51 |
| **total** | **78** | | | **US$ 6,02** |

Geração: 33 tentativas, 30 aceitas; rejeições: {'A feature criada possui uma correlação superior a 95.00%.com outras já': 1, "erro ao executar compute_feature: 'data' is both an index level and a ": 2}.

## Tabela 1: composição (rota DSPy)

| Conjunto | Versão | só Trends | Trends + outra fonte | sem Trends | Total |
|---|---|---|---|---|---|
| Aceitas | v7 (oficial) | 5 | 40 | 15 | 60 |
| Aceitas | robustez | 6 | 28 | 26 | 60 |
| Top-10 | v7 (oficial) | 1 | 6 | 3 | 10 |
| Top-10 | robustez | 0 | 3 | 7 | 10 |

Top-10 da DSPy por rodada de origem: v7 {1: 9, 2: 1}; robustez {1: 5, 2: 5}.

## Melhor candidata da DSPy (1ª do Top-10)

**v7 (oficial)** (id 41, rodada 1): IC +0,0543, Sharpe +1,60 na descoberta. "Um pico de atenção de busca por "inflação" acima do padrão histórico funciona como sinal de regime de ansiedade inflacionária do investidor de varejo; empresas com margem líquida elevada têm maior poder de repasse de custos (pricing power) e tendem a sofrer menos esse choque, enquanto empresas de margem baixa são penalizadas de forma desproporcional, antecipando diferenciação no retorno em excesso do mês seguinte dentro do mesmo regime macro."

**robustez** (id 41, rodada 1): IC +0,0543, Sharpe +1,60 na descoberta. "Um pico de atenção de busca por "inflação" acima do padrão histórico funciona como sinal de regime de ansiedade inflacionária do investidor de varejo; empresas com margem líquida elevada têm maior poder de repasse de custos (pricing power) e tendem a sofrer menos esse choque, enquanto empresas de margem baixa são penalizadas de forma desproporcional, antecipando diferenciação no retorno em excesso do mês seguinte dentro do mesmo regime macro."

## IC e Sharpe das features (média simples, como na Tabela 6)

| Configuração | Versão | IC descoberta | IC avaliação | Sharpe descoberta | Sharpe avaliação |
|---|---|---|---|---|---|
| dspy | v7 (oficial) | +0,022 | +0,002 | +0,83 | +0,17 |
| dspy | robustez | +0,041 | +0,013 | +1,07 | +0,26 |
| combined | v7 (oficial) | +0,026 | +0,002 | +0,75 | +0,15 |
| combined | robustez | +0,035 | +0,008 | +0,88 | +0,20 |

Correlação média entre as rodadas da DSPy (maior |correlação| de cada feature do Top-10 da rodada 1 com as da rodada 2, dados até 2021, membros): v7 +0,15; robustez +0,16.

## Modelos

| Configuração | Versão | Modelo escolhido | IC validação | IC avaliação (t) | IC 2025–26 (t) |
|---|---|---|---|---|---|
| dspy | v7 (oficial) | gru | +0,0024 | −0,0068 (−0,29) | +0,0158 (+0,36) |
| dspy | robustez | random_forest | −0,0111 | +0,0661 (+2,19) | +0,0675 (+1,97) |
| combined | v7 (oficial) | xgboost | +0,0129 | −0,0054 (−0,26) | +0,0424 (+1,76) |
| combined | robustez | lstm | −0,0202 | +0,0344 (+1,05) | +0,0241 (+0,69) |

## Carteiras (líquido de 20 bps por perna, jan/2022–mai/2026)

| Carteira | Regime | Versão | Acumulado líquido | Sharpe líquido | Máx. drawdown (bruto) | Giro |
|---|---|---|---|---|---|---|
| dspy | com | v7 (oficial) | +59,5% | −0,00 | −17,2% | +0,11 |
| dspy | com | robustez | +58,8% | −0,01 | −17,0% | +0,07 |
| dspy | sem | v7 (oficial) | +56,9% | −0,02 | −18,6% | +0,08 |
| dspy | sem | robustez | +58,8% | −0,01 | −18,1% | +0,04 |
| combined | com | v7 (oficial) | +38,9% | −0,17 | −16,8% | +0,35 |
| combined | com | robustez | +58,8% | −0,01 | −17,0% | +0,07 |
| combined | sem | v7 (oficial) | +29,3% | −0,24 | −21,7% | +0,38 |
| combined | sem | robustez | +58,8% | −0,01 | −18,1% | +0,04 |

## Alfa ativo líquido da Combined (com regime; Carhart, fatores próprios, t de Newey-West)

| Versão | α % a.m. (t) | R² |
|---|---|---|
| v7 (oficial) | −0,27 (−2,38) | +0,04 |
| robustez | +0,00 (—) | — |

Na robustez, o IC de validação da DSPy (−0,0111) e o da Combined (−0,0202) são negativos: pela regra da v7, as duas ficam sem views e a carteira é igual à do BL sem views (retorno ativo nulo, sem regressão possível).
