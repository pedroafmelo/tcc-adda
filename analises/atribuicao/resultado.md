# Atribuição de performance por fatores (v6)

Gerado por `rodar.py`. Retorno mensal em excesso ao CDI regredido nos fatores próprios (metodologia
NEFIN, `data/raw/fatores/fatores_2026-11-21.parquet`). Carteiras formadas de jan/2022 a mai/2026
(retornos de fev/2022 a jun/2026, 53 meses). Coeficiente (t de Newey-West); α em % ao mês.
Conferência do alinhamento: R² do Ibovespa no Mkt-Rf = 0,97 (mês certo) contra 0,01 (mês errado).
Carteiras BL refeitas com a esteira e conferidas mês a mês contra `comparacao_run_backtest.json`.

## 1. Carhart, retorno total, líquido de custos

| Carteira | Regime | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |
|---|---|---|---|---|---|---|---|
| Ibovespa | — | +0,07 (+0,64) | +1,06 (+33,64) | +0,03 (+1,01) | +0,01 (+0,38) | +0,01 (+0,32) | 0,97 |
| BL Baseline (RF) | com | −0,09 (−0,41) | +1,05 (+36,48) | +0,03 (+0,52) | +0,03 (+0,68) | +0,12 (+2,45) | 0,94 |
| BL Baseline (RF) | sem | +0,03 (+0,16) | +1,04 (+31,67) | +0,08 (+1,58) | +0,01 (+0,24) | +0,09 (+2,15) | 0,95 |
| BL Structured (GRU, sem views) | com | +0,09 (+0,52) | +1,08 (+40,85) | −0,01 (−0,13) | +0,04 (+0,86) | +0,02 (+0,57) | 0,97 |
| BL Structured (GRU, sem views) | sem | +0,17 (+1,68) | +1,08 (+41,39) | +0,06 (+2,04) | +0,01 (+0,43) | +0,00 (+0,04) | 0,98 |
| BL DSPy (GRU) | com | +0,15 (+0,74) | +1,07 (+45,26) | −0,02 (−0,40) | +0,06 (+1,17) | −0,01 (−0,23) | 0,96 |
| BL DSPy (GRU) | sem | +0,18 (+1,41) | +1,06 (+35,60) | +0,05 (+1,37) | +0,03 (+1,30) | −0,03 (−1,29) | 0,98 |
| BL Combined (XGBoost) | com | −0,22 (−0,87) | +1,12 (+18,36) | −0,02 (−0,25) | +0,11 (+1,54) | +0,02 (+0,40) | 0,91 |
| BL Combined (XGBoost) | sem | −0,31 (−1,16) | +1,13 (+18,99) | +0,06 (+0,69) | +0,05 (+0,90) | +0,01 (+0,22) | 0,92 |
| BL sem views (referência) | com | +0,09 (+0,52) | +1,08 (+40,85) | −0,01 (−0,13) | +0,04 (+0,86) | +0,02 (+0,57) | 0,97 |
| BL sem views (referência) | sem | +0,17 (+1,68) | +1,08 (+41,39) | +0,06 (+2,04) | +0,01 (+0,43) | +0,00 (+0,04) | 0,98 |

## 2. Carhart, retorno ATIVO das views (carteira − BL sem views, mesmo regime)

O que as views acrescentam à referência. α e betas = diferença entre os da carteira e os da referência.

| Carteira | Regime | α líquido % a.m. (t) | α bruto % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² |
|---|---|---|---|---|---|---|---|---|
| BL Baseline (RF) | com | −0,18 (−1,70) | −0,12 (−1,16) | −0,03 (−1,94) | +0,04 (+1,07) | −0,01 (−0,35) | +0,09 (+3,42) | 0,34 |
| BL Baseline (RF) | sem | −0,14 (−1,19) | −0,07 (−0,57) | −0,04 (−2,41) | +0,02 (+0,73) | +0,00 (+0,01) | +0,09 (+3,65) | 0,36 |
| BL DSPy (GRU) | com | +0,05 (+1,30) | +0,07 (+1,70) | −0,01 (−0,90) | −0,02 (−1,74) | +0,02 (+1,84) | −0,03 (−3,51) | 0,21 |
| BL DSPy (GRU) | sem | +0,01 (+0,26) | +0,04 (+0,65) | −0,01 (−1,26) | −0,01 (−0,75) | +0,02 (+2,02) | −0,03 (−3,34) | 0,16 |
| BL Combined (XGBoost) | com | −0,31 (−2,33) | −0,19 (−1,37) | +0,04 (+0,59) | −0,02 (−0,26) | +0,06 (+1,38) | −0,00 (−0,11) | 0,05 |
| BL Combined (XGBoost) | sem | −0,48 (−2,14) | −0,33 (−1,48) | +0,06 (+0,86) | +0,00 (+0,01) | +0,04 (+0,80) | +0,01 (+0,17) | 0,04 |

Structured fica de fora: sem views, o retorno ativo é zero.

## 3. Modelo estendido (+ IML, BAB), retorno total, líquido, com regime

| Carteira | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | IML | BAB | R² |
|---|---|---|---|---|---|---|---|---|
| Ibovespa | +0,05 (+0,59) | +1,08 (+38,51) | +0,11 (+1,98) | +0,02 (+0,62) | +0,02 (+0,67) | −0,11 (−2,15) | −0,02 (−0,66) | 0,98 |
| BL Baseline (RF) | −0,13 (−0,69) | +1,05 (+21,85) | +0,18 (+2,33) | +0,04 (+0,77) | +0,12 (+3,47) | −0,20 (−2,91) | −0,01 (−0,17) | 0,95 |
| BL Structured (GRU, sem views) | +0,06 (+0,36) | +1,07 (+29,94) | +0,13 (+1,81) | +0,04 (+0,87) | +0,03 (+0,81) | −0,17 (−2,29) | +0,00 (+0,12) | 0,97 |
| BL DSPy (GRU) | +0,11 (+0,64) | +1,07 (+26,70) | +0,10 (+1,14) | +0,06 (+1,19) | −0,01 (−0,18) | −0,15 (−1,66) | −0,00 (−0,05) | 0,97 |
| BL Combined (XGBoost) | −0,25 (−1,03) | +1,15 (+9,71) | +0,07 (+0,46) | +0,11 (+1,62) | +0,03 (+0,56) | −0,13 (−0,94) | −0,04 (−0,52) | 0,92 |
| BL sem views (referência) | +0,06 (+0,36) | +1,07 (+29,94) | +0,13 (+1,81) | +0,04 (+0,87) | +0,03 (+0,81) | −0,17 (−2,29) | +0,00 (+0,12) | 0,97 |

Todas as combinações (bruto e líquido, com e sem regime, total e ativo, os dois modelos): `resultado.csv`.
