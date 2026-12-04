# IC na amostra comum (c14)

Gerado por `analises/ic_amostra_comum/rodar.py` (v7: features e modelos de `artefatos/v6`). Amostra comum = ativos-mês em que a Combined tem as 20 features após o ffill e alvo definido (as linhas do modelo da Combined).

- Linhas com alvo: 14518; amostra comum: 8860 (61,0%); Baseline completa (ffill) com alvo: 13218. Na amostra comum, a Baseline tem as 5 features (ffill) em 8833 de 8860 linhas.

## 1. Features (Tabela 6 na amostra comum)

Mesma conta da Tabela 6 (feature crua normalizada no mês, só membros, sem ffill), com o alvo restrito à amostra comum. Média simples entre as features, cada uma na direção em que foi escrita.

| Configuração | Features | IC descoberta (Tab. 6) | IC descoberta (comum) | IC avaliação (Tab. 6) | IC avaliação (comum) | Sharpe descoberta (Tab. 6) | Sharpe descoberta (comum) | Sharpe avaliação (Tab. 6) | Sharpe avaliação (comum) |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 5 | +0,015 | +0,013 | +0,025 | +0,026 | −0,19 | −0,09 | +0,35 | +0,34 |
| Structured | 10 | +0,029 | +0,028 | +0,003 | +0,003 | +0,68 | +0,51 | +0,13 | +0,11 |
| DSPy | 10 | +0,022 | +0,019 | +0,002 | +0,006 | +0,83 | +0,49 | +0,17 | +0,16 |
| Combined | 20 | +0,026 | +0,023 | +0,002 | +0,005 | +0,75 | +0,50 | +0,15 | +0,14 |

Baseline por feature, na amostra comum:

| id | IC descoberta | IC avaliação | Sharpe descoberta | Sharpe avaliação |
|---|---|---|---|---|
| 0 | +0,100 | +0,050 | +1,12 | +0,56 |
| 1 | −0,018 | +0,071 | −0,69 | +1,14 |
| 2 | −0,011 | −0,070 | −0,01 | −0,77 |
| 3 | +0,013 | +0,066 | +0,15 | +0,87 |
| 125 | −0,019 | +0,011 | −1,04 | −0,10 |

## 2. Modelo da Baseline (RF, Tabela 7 na amostra comum)

RF com os hiperparâmetros escolhidos ({'n_estimators': 300, 'max_depth': 3, 'min_samples_leaf': 10}), protocolo v6 (alvo z, ensemble de 10 sementes). t de Newey-West com defasagens floor(4(n/100)^(2/9)), como na Tabela 7. (a) = modelo oficial, IC só nas linhas da amostra comum; (b) = RF retreinado só com as linhas da amostra comum.

| Janela | Amostra própria: IC (t) | (a) Pontuado na comum: IC (t) | (b) Retreinado na comum: IC (t) | Meses |
|---|---|---|---|---|
| Validação (2016–2021) | +0,0132 (+0,49) | +0,0396 (+1,23) | +0,0285 (+0,87) | 72 |
| Avaliação (2022–mai/2026) | +0,0447 (+1,68) | +0,0457 (+1,63) | +0,0368 (+1,29) | 53 |
## Conclusão

A vantagem da Baseline **se mantém** na amostra comum. Nas features, a Baseline fica com IC de +0,026 e Sharpe de +0,34 na
avaliação, praticamente os mesmos da Tabela 6 (+0,025 e +0,35), contra IC de +0,003 a +0,006 e Sharpe de +0,11 a +0,16 das
configurações dos LLMs na mesma amostra. Na descoberta, as LLMs continuam à frente (é onde foram selecionadas). No modelo, o
RF da Baseline restrito à amostra comum tem IC **maior** que na amostra própria na validação (+0,0396, t = 1,23, contra
+0,0132) e igual na avaliação (+0,0457, t = 1,63, contra +0,0447). Retreinado só com essas linhas, fica em +0,0285 (t = 0,87)
na validação e +0,0368 (t = 1,29) na avaliação. Em todos os casos o IC fica acima do da Combined na Tabela 7 (XGBoost: +0,0129
na validação e −0,0054 na avaliação, na amostra da Combined, que é a própria amostra comum), e nenhum é significativo a 5%. A
amostra maior não explica a vantagem da Baseline. As linhas a mais (fora da amostra comum), na verdade, diluem o IC do RF na validação.
