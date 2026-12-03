# Atribuição de performance por fatores (v7)

Gerado por `rodar.py`. Retorno mensal em excesso ao CDI regredido nos fatores próprios (metodologia
NEFIN, `data/raw/fatores/fatores_2026-11-21.parquet`). Carteiras formadas de jan/2022 a mai/2026
(retornos de fev/2022 a jun/2026, 53 meses). Coeficiente (t de Newey-West); α em % ao mês.
Conferência do alinhamento: R² do Ibovespa no Mkt-Rf = 0,97 (mês certo) contra 0,01 (mês errado).
Carteiras BL refeitas com a esteira e conferidas mês a mês contra `comparacao_run_backtest.json`.

## 1. Carhart, retorno total, líquido de custos

| Carteira | Regime | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |
|---|---|---|---|---|---|---|---|
| Ibovespa | — | +0,07 (+0,64) | +1,06 (+33,64) | +0,03 (+1,01) | +0,01 (+0,38) | +0,01 (+0,32) | 0,97 |
| BL Baseline (RF) | com | −0,07 (−0,33) | +1,05 (+38,18) | +0,03 (+0,50) | +0,03 (+0,52) | +0,11 (+2,44) | 0,95 |
| BL Baseline (RF) | sem | +0,04 (+0,24) | +1,04 (+34,46) | +0,07 (+1,60) | +0,00 (+0,10) | +0,09 (+2,18) | 0,95 |
| BL Structured (GRU, sem views) | com | +0,09 (+0,52) | +1,08 (+40,85) | −0,01 (−0,13) | +0,04 (+0,86) | +0,02 (+0,57) | 0,97 |
| BL Structured (GRU, sem views) | sem | +0,17 (+1,68) | +1,08 (+41,39) | +0,06 (+2,04) | +0,01 (+0,43) | +0,00 (+0,04) | 0,98 |
| BL DSPy (GRU) | com | +0,14 (+0,72) | +1,07 (+44,45) | −0,02 (−0,37) | +0,06 (+1,10) | −0,00 (−0,08) | 0,96 |
| BL DSPy (GRU) | sem | +0,18 (+1,44) | +1,07 (+36,23) | +0,05 (+1,45) | +0,03 (+1,13) | −0,02 (−1,03) | 0,98 |
| BL Combined (XGBoost) | com | −0,18 (−0,76) | +1,11 (+20,05) | −0,03 (−0,33) | +0,09 (+1,44) | +0,03 (+0,58) | 0,93 |
| BL Combined (XGBoost) | sem | −0,23 (−1,02) | +1,12 (+20,83) | +0,05 (+0,69) | +0,04 (+0,79) | +0,01 (+0,34) | 0,94 |
| BL sem views (referência) | com | +0,09 (+0,52) | +1,08 (+40,85) | −0,01 (−0,13) | +0,04 (+0,86) | +0,02 (+0,57) | 0,97 |
| BL sem views (referência) | sem | +0,17 (+1,68) | +1,08 (+41,39) | +0,06 (+2,04) | +0,01 (+0,43) | +0,00 (+0,04) | 0,98 |

## 2. Carhart, retorno ATIVO das views (carteira − BL sem views, mesmo regime)

O que as views acrescentam à referência. α e betas = diferença entre os da carteira e os da referência.

| Carteira | Regime | α líquido % a.m. (t) | α bruto % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |
|---|---|---|---|---|---|---|---|---|
| BL Baseline (RF) | com | −0,16 (−1,68) | −0,11 (−1,15) | −0,03 (−2,18) | +0,03 (+1,08) | −0,02 (−0,67) | +0,09 (+3,41) | 0,38 |
| BL Baseline (RF) | sem | −0,13 (−1,21) | −0,06 (−0,58) | −0,04 (−2,71) | +0,02 (+0,62) | −0,01 (−0,24) | +0,09 (+3,81) | 0,41 |
| BL DSPy (GRU) | com | +0,05 (+1,33) | +0,06 (+1,72) | −0,01 (−0,78) | −0,01 (−1,86) | +0,01 (+1,57) | −0,03 (−3,33) | 0,20 |
| BL DSPy (GRU) | sem | +0,01 (+0,23) | +0,03 (+0,61) | −0,01 (−1,12) | −0,01 (−0,88) | +0,02 (+1,73) | −0,03 (−3,20) | 0,14 |
| BL Combined (XGBoost) | com | −0,27 (−2,38) | −0,16 (−1,38) | +0,03 (+0,58) | −0,02 (−0,38) | +0,05 (+1,24) | +0,00 (+0,06) | 0,04 |
| BL Combined (XGBoost) | sem | −0,40 (−2,20) | −0,27 (−1,47) | +0,05 (+0,82) | −0,00 (−0,07) | +0,03 (+0,67) | +0,01 (+0,27) | 0,03 |

Structured fica de fora: sem views, o retorno ativo é zero.

## 3. Modelo estendido (+ IML, BAB), retorno total, líquido, com regime

| Carteira | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | IML | BAB | R² |
|---|---|---|---|---|---|---|---|---|
| Ibovespa | +0,05 (+0,59) | +1,08 (+38,51) | +0,11 (+1,98) | +0,02 (+0,62) | +0,02 (+0,67) | −0,11 (−2,15) | −0,02 (−0,66) | 0,98 |
| BL Baseline (RF) | −0,11 (−0,62) | +1,05 (+22,78) | +0,18 (+2,45) | +0,03 (+0,59) | +0,12 (+3,49) | −0,20 (−3,05) | −0,00 (−0,08) | 0,95 |
| BL Structured (GRU, sem views) | +0,06 (+0,36) | +1,07 (+29,94) | +0,13 (+1,81) | +0,04 (+0,87) | +0,03 (+0,81) | −0,17 (−2,29) | +0,00 (+0,12) | 0,97 |
| BL DSPy (GRU) | +0,11 (+0,61) | +1,07 (+27,46) | +0,10 (+1,23) | +0,06 (+1,13) | +0,00 (+0,00) | −0,15 (−1,75) | −0,00 (−0,02) | 0,97 |
| BL Combined (XGBoost) | −0,20 (−0,89) | +1,15 (+10,54) | +0,05 (+0,33) | +0,10 (+1,53) | +0,03 (+0,74) | −0,11 (−0,82) | −0,03 (−0,54) | 0,93 |
| BL sem views (referência) | +0,06 (+0,36) | +1,07 (+29,94) | +0,13 (+1,81) | +0,04 (+0,87) | +0,03 (+0,81) | −0,17 (−2,29) | +0,00 (+0,12) | 0,97 |

Todas as combinações (bruto e líquido, com e sem regime, total e ativo, os dois modelos): `resultado.csv`.
