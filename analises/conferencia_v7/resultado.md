# Conferência de números do texto (v7)

Gerado a partir de `rodar.py` (lê os resultados das análises da v7; nada é recalculado).

| Número | Texto | v7 | Fonte |
|---|---|---|---|
| Tempo de update-data (macro, VIX, fatores) + train + regime + backtest + allocate | 3,9 min | **3,4 min** (203 s: update-data 43,8; train 89,3; regime 6,1; backtest 56,1; allocate 8,0) | `analises/tempos_v7/resultado.md`, medido de novo em 03/12 |
| Combined com regime, acumulado líquido 2025–2026 | 32,6% | **32,6%** ✓ | `analises/carteiras/tabelas/carteiras_2025_26.md` |
| set/2022, Combined com regime: VIVT3, CPFE3, EGIE3, VALE3 | 10%, 4,9%, 4,1%, teto | **10,0%, 4,9%, 4,1%, 10,0% (teto)** ✓ | `analises/estudo_caso/resultado.md` |
| Distância da view da VIVT3 ao equilíbrio (Q − Π) | +0,03 p.p. | **+0,03 p.p.** ✓ (Π 0,14%, Q 0,17% ao mês) | idem |
| t de MQO do α ativo líquido da Combined | −1,62 | **−1,62** ✓ (NW −2,38) | `analises/atribuicao_nefin/resultado.md` |
| Baseline com regime, faixa do acumulado nos demais g | 56,4% a 58,1% | **56,4% a 58,1%** ✓ (g = 1,5 a 4) | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` |
| Baseline vs referência com 100 bps | 16,9 pontos | **16,9** ✓ (32,6% contra 49,5%) | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` |

**Exposição setorial:** sim, ainda vale. Nos cinco subsetores citados, a referência (BL sem views) fica abaixo do Ibovespa
em intermediários financeiros (16,2% contra 17,8%), petróleo (14,3% contra 16,6%) e mineração (11,8% contra 14,0%), e acima
em energia elétrica (12,0% contra 10,7%) e telecomunicações (3,9% contra 1,6%). A Combined acentua a inclinação em todos,
exceto mineração: 14,3%, 13,2%, **12,1%** (menos subponderada que a referência), 14,1% e 4,1%. Atenção ao "em todos os
setores": a frase vale para os cinco citados. Considerando os 29 subsetores, a Combined acentua a inclinação da referência
em 16.

**Redação no estudo de caso:** os pesos 0,9% (VIVT3), 0,3% (CPFE3), 0,5% (EGIE3) e 16,3% (VALE3) são os do **Ibovespa
renormalizado entre os investíveis** (os pesos de equilíbrio do prior), e não os da carteira BL sem views (que, com regime e
teto, também limita a VALE3 a 10%). Se no texto "carteira de referência" significar o BL sem views, como na Tabela de
carteiras, a frase precisa dizer "no Ibovespa" ou "nos pesos de equilíbrio".
