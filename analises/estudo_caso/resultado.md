# Estudo de caso: decisão de 2022-09 (carteira de out/2022)

Gerado por `rodar.py`; mesma carteira do `adda allocate --mes 2022-09` e da linha do backtest.

- Configuração: combined, com regime. Regime do mês: estresse (fator g = 2: δ e Ω multiplicados por 2).
- δ implícito -0,43; δ usado 2,50 (contingência); δ efetivo no otimizador = δ · g = 5,00.
- IC de validação usado na calibração das views: +0,0129; views em 65 ativos.
- Carteira com 42 ativos; Ibovespa renormalizado entre os investíveis com 84.
- Excluídos por liquidez: nenhum; por histórico curto: ASAI3, AUAU3, BRAV3, CASH3, CMIN3, IGTI11, RAIZ4, RDOR3.

## Os 10 ativos mais afastados do Ibovespa

| Ativo | Peso na carteira | Peso no Ibovespa | Diferença | Π (prior) | Q (view) | Q − Π |
|---|---|---|---|---|---|---|
| VIVT3 | +10,0% | +0,9% | +9,1% | +0,14% | +0,17% | +0,03% |
| VALE3 | +10,0% | +16,3% | -6,3% | +0,96% | +0,85% | -0,11% |
| KLBN11 | +6,5% | +0,6% | +5,8% | +0,19% | +0,30% | +0,11% |
| BBDC4 | +0,0% | +5,1% | -5,1% | +1,06% | — | — |
| CPFE3 | +4,9% | +0,3% | +4,6% | +0,51% | +0,54% | +0,03% |
| PETR4 | +2,9% | +6,8% | -3,9% | +1,57% | +1,69% | +0,12% |
| EGIE3 | +4,1% | +0,5% | +3,6% | +0,42% | +0,43% | +0,01% |
| WEGE3 | +5,9% | +2,4% | +3,5% | +0,34% | +0,29% | -0,05% |
| PETR3 | +1,6% | +4,4% | -2,8% | +1,50% | +1,61% | +0,11% |
| B3SA3 | +1,0% | +3,8% | -2,8% | +0,94% | +0,90% | -0,05% |

## Mudanças contra a carteira de ago/2022

- Entradas: AMER3, AZZA3, CRFB3, ITSA4, SUZB3, TOTS3.
- Saídas: BEEF3, CMIG4, GGBR4, GOAU4, HYPE3.

## Avisos do allocate

- δ implícito saiu -0,43 (<= 0): usado o δ de contingência 2,50
- fora por histórico curto (< 24 meses): ASAI3, AUAU3, BRAV3, CASH3, CMIN3, IGTI11, RAIZ4, RDOR3
