# Combined com regime e Ibovespa nas carteiras de jan/2022 a dez/2024

Gerado por `analises/versoes_janela_2022_2024/rodar.py`. Retorno bruto mensal oficial da v7 (`alocacao/resultados/versoes/v7_rede_calibrada/comparacao_run_backtest.json`); giro a partir de `saidas/v7/backtest/pesos.csv`. Nada da esteira foi rodado.

Convenção: 36 meses de decisão (jan/2022 a dez/2024); cada carteira rende do fim do mês de decisão ao fim do mês seguinte, então os retornos vão de fev/2022 a jan/2025. É a mesma convenção da Tabela 19 (commit `f8aced4`): mesmas 36 chaves, e o Ibovespa mês a mês é idêntico nas duas.

| | v7 (oficial) | Tabela 19 (`f8aced4`) |
|---|---|---|
| Combined com regime, acumulado bruto | +9,94% | +71,91% |
| Combined com regime, acumulado líquido, 20 bps em cada perna (convenção da v7) | +4,79% | — (o JSON de `f8aced4` não guarda o giro mês a mês) |
| Combined com regime, acumulado líquido, 20 bps numa perna (convenção da Tabela 19) | +7,33% | +63,86% |
| Giro médio de uma perna | 0,34 | 0,69 |
| Giro médio de duas pernas (Σ\|Δw\|, o "1,38" da Tabela 19) | 0,69 | 1,38 |
| Ibovespa, acumulado | +12,48% | +12,48% |

O 1º mês (jan/2022) não paga custo nas duas versões. A Tabela 19 cobrava 20 bps sobre metade do giro de duas pernas, isto é, metade do custo que a v7 cobra; a linha "numa perna" refaz a v7 com essa regra.
