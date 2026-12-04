# Atribuição com os fatores oficiais do NEFIN (c19)

Gerado por `analises/atribuicao_nefin/rodar.py`. Carhart (Mkt-Rf, SMB, HML, WML), com regime, líquido de 20 bps por perna; excesso ao CDI; t de Newey-West com 3 defasagens; α em % ao mês. Fatores NEFIN: `nefin_factors_2026-12-03.csv` (baixado em 03/12/2026, diário até 08/09/2026). "NEFIN (cópia local)" = `data/raw/others/nefin_factors.csv`, versão anterior do mesmo arquivo (até 02/06/2026, a usada na Figura dos fatores): o NEFIN revisou as séries entre as duas versões, e com ela junho/2026 fica de fora (52 meses).

- Período com NEFIN: carteiras formadas de 01/2022 a 05/2026 (retornos de 02/2022 a 06/2026), 53 meses, ou seja, a avaliação inteira (53 meses).
- Correlação mensal próprio × NEFIN nesses meses: Mkt-Rf 0,99, SMB 0,75, HML 0,58, WML 0,73.

## 1. Retorno total em excesso ao CDI

| Carteira | Fatores | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² | Meses |
|---|---|---|---|---|---|---|---|---|
| BL Baseline (RF) | próprios | −0,07 (−0,33) | +1,05 (+38,18) | +0,03 (+0,50) | +0,03 (+0,52) | +0,11 (+2,44) | 0,95 | 53 |
| BL Baseline (RF) | NEFIN | −0,00 (−0,03) | +1,00 (+32,81) | −0,03 (−1,10) | −0,01 (−0,32) | +0,08 (+2,67) | 0,96 | 53 |
| BL Baseline (RF) | NEFIN (cópia local) | +0,01 (+0,03) | +0,96 (+18,35) | −0,01 (−0,15) | +0,05 (+1,14) | +0,08 (+1,59) | 0,94 | 52 |
| BL DSPy (GRU) | próprios | +0,14 (+0,72) | +1,07 (+44,45) | −0,02 (−0,37) | +0,06 (+1,10) | −0,00 (−0,08) | 0,96 | 53 |
| BL DSPy (GRU) | NEFIN | +0,12 (+0,93) | +1,02 (+36,44) | −0,05 (−1,54) | −0,00 (−0,05) | −0,03 (−1,18) | 0,97 | 53 |
| BL DSPy (GRU) | NEFIN (cópia local) | +0,16 (+0,71) | +0,98 (+18,66) | −0,01 (−0,12) | +0,07 (+1,44) | −0,02 (−0,34) | 0,95 | 52 |
| BL Combined (XGBoost) | próprios | −0,18 (−0,76) | +1,11 (+20,05) | −0,03 (−0,33) | +0,09 (+1,44) | +0,03 (+0,58) | 0,93 | 53 |
| BL Combined (XGBoost) | NEFIN | −0,13 (−0,64) | +1,02 (+19,07) | −0,05 (−1,14) | +0,01 (+0,25) | −0,05 (−1,73) | 0,93 | 53 |
| BL Combined (XGBoost) | NEFIN (cópia local) | −0,08 (−0,26) | +1,02 (+14,01) | −0,04 (−0,68) | +0,10 (+1,70) | −0,01 (−0,17) | 0,92 | 52 |
| BL sem views (referência) | próprios | +0,09 (+0,52) | +1,08 (+40,85) | −0,01 (−0,13) | +0,04 (+0,86) | +0,02 (+0,57) | 0,97 | 53 |
| BL sem views (referência) | NEFIN | +0,10 (+0,85) | +1,02 (+39,70) | −0,05 (−1,59) | −0,01 (−0,38) | −0,00 (−0,18) | 0,97 | 53 |
| BL sem views (referência) | NEFIN (cópia local) | +0,16 (+0,73) | +0,99 (+20,32) | −0,01 (−0,25) | +0,05 (+1,18) | +0,00 (+0,09) | 0,96 | 52 |

## 2. Retorno ativo contra o BL sem views

| Carteira | Fatores | α % a.m. (t) | Mkt-Rf | SMB | HML | WML | R² | Meses |
|---|---|---|---|---|---|---|---|---|
| BL Baseline (RF) | próprios | −0,16 (−1,68) | −0,03 (−2,18) | +0,03 (+1,08) | −0,02 (−0,67) | +0,09 (+3,41) | 0,38 | 53 |
| BL Baseline (RF) | NEFIN | −0,11 (−1,24) | −0,02 (−1,14) | +0,02 (+0,84) | +0,00 (+0,11) | +0,08 (+3,32) | 0,43 | 53 |
| BL Baseline (RF) | NEFIN (cópia local) | −0,15 (−1,41) | −0,03 (−1,57) | +0,01 (+0,35) | −0,00 (−0,11) | +0,08 (+2,81) | 0,35 | 52 |
| BL DSPy (GRU) | próprios | +0,05 (+1,33) | −0,01 (−0,78) | −0,01 (−1,86) | +0,01 (+1,57) | −0,03 (−3,33) | 0,20 | 53 |
| BL DSPy (GRU) | NEFIN | +0,02 (+0,47) | −0,01 (−0,90) | −0,00 (−0,22) | +0,01 (+1,67) | −0,02 (−2,50) | 0,18 | 53 |
| BL DSPy (GRU) | NEFIN (cópia local) | +0,01 (+0,21) | −0,01 (−0,79) | +0,01 (+0,75) | +0,02 (+2,08) | −0,02 (−2,18) | 0,20 | 52 |
| BL Combined (XGBoost) | próprios | −0,27 (−2,38) | +0,03 (+0,58) | −0,02 (−0,38) | +0,05 (+1,24) | +0,00 (+0,06) | 0,04 | 53 |
| BL Combined (XGBoost) | NEFIN | −0,23 (−1,59) | −0,00 (−0,05) | −0,00 (−0,09) | +0,03 (+0,76) | −0,05 (−1,53) | 0,05 | 53 |
| BL Combined (XGBoost) | NEFIN (cópia local) | −0,23 (−1,51) | +0,03 (+0,50) | −0,03 (−1,37) | +0,04 (+0,90) | −0,01 (−0,37) | 0,04 | 52 |

## 3. t de MQO do alfa ativo líquido da Combined (fatores próprios, com regime)

α = −0,27% a.m.; t de MQO (erro-padrão clássico) = −1,62; t de Newey-West = −2,38; 53 meses.
