# Tempo de cada etapa do ADDA

Gerado por `rodar.py`. Máquina: MacBook (Apple Silicon, 10 CPUs, 16 GB de RAM). Ciclo de decisão mensal medido de ponta a ponta pela CLI em 23/11/2026, com a máquina parada; ciclo de pesquisa do registro de tempos da pesquisa.

| Ciclo | Etapa | Tempo | Detalhe e origem |
|---|---|---|---|
| Mensal | Extração: macro (BCB/IBGE), VIX e fatores | 18,8 s | macro 7,2 s, VIX 1,9 s, fatores 3,3 s; medido (`adda update-data`) |
| Mensal | Extração: Google Trends (345 termos, SerpApi) | ≈ 41,4 min | estimado: 4,2 s por busca na amostra de 10 termos + 3 s de pausa; faixa 32,1 min (só termos pouco buscados) a 50,6 min (só muito buscados) |
| Mensal | Extração: Economatica (importação e conferência do export) | 18,9 s | medido (`adda update-data --fontes economatica`): conversão 0,6 s, o resto é a conferência e o universo; a exportação na Economatica é manual. O export de 23/11 foi recusado em 15,8 s (sem o setor financeiro, ver `conferencia_economatica_2026-11-23.md`); o tempo do caminho completo é com `--aceitar-divergencias`, e fundamentos e cadastro regravados do snapshot |
| Anual | Treino dos modelos: 4 configurações × 5 blocos anuais × 10 sementes | 2,0 min | medido (`adda train`); retreino reproduz a v6 (maior diferença 2e-15) |
| Uma vez | Regime: ajuste do SJM (treino até dez/2021; todo mês só decodifica, dentro do allocate) | 7,9 s | medido (`adda regime`) |
| Mensal | Carteira do mês + PDF (previsões, regime, BL) | 11,2 s | medido (`adda allocate`) |
| Reprodução | Backtest completo da avaliação (todas as estratégias, tabelas e figuras) | 76,5 s | medido (`adda backtest`); BL de uma estratégia na janela ≈ 1,5 s |
| Pesquisa | Geração de features: Structured | 14,4 s por tentativa | rodada de tempo: 21,5 min em 90 tentativas |
| Pesquisa | Geração de features: compilação MIPRO (DSPy) | 16,0 min | rodada de tempo, por rodada |
| Pesquisa | Geração de features: DSPy | 37,0 s por tentativa | rodada de tempo: ≈ 32,1 min em 52 tentativas (log) |
| Pesquisa | Geração das 2 rodadas oficiais (138 tentativas + 2 MIPRO) | ≈ 88,1 min | estimado: tentativas oficiais × tempo por tentativa + 2 compilações |
| Pesquisa | Seleção de modelo e hiperparâmetros (16 tunings + 4 repontuações) | 24,8 min | medido na seleção da v6 (22/11/2026) |
| Pesquisa | Previsões walk-forward dos 4 vencedores (5 blocos × 10 sementes) | 82,5 s | baseline 16,6 s, combined 8,8 s, dspy 29,9 s, structured 27,1 s |
| Pesquisa | Ablação do Trends (macro, 100 sementes) | 18,1 min | 10,9 s por semente |
| Pesquisa | Ablação do Trends (por ativo, 100 sementes) | 21,1 min | 12,7 s por semente |

Ciclo mensal: 48,9 s de máquina (update-data de macro, VIX e fatores + importação da Economatica + allocate), mais ≈ 41,4 min de coleta do Trends e a exportação manual da Economatica. Uma vez por ano, mais 2,0 min de treino. Comandos do ciclo de decisão em sequência (update-data, train, regime, backtest, allocate): 3,9 min.

Amostra do Trends:

| Termo | Categoria | Grupo | Meses zerados no snapshot | Segundos |
|---|---|---|---|---|
| Iguatemi | empresa | mais buscados | 0,0% | 6,5 |
| Qualicorp | empresa | mais buscados | 0,0% | 6,4 |
| Even | empresa | mais buscados | 0,0% | 1,6 |
| Eztec | empresa | mais buscados | 0,0% | 12,8 |
| Marfrig | empresa | mais buscados | 0,0% | 1,7 |
| holdings diversificadas | setor | menos buscados | 99,5% | 1,1 |
| serviços médico-hospitalares análises e diagnósticos | setor | menos buscados | 99,5% | 2,0 |
| Cosan Logística | empresa | menos buscados | 99,5% | 1,6 |
| ALLL11 | ticker | menos buscados | 99,5% | 6,5 |
| TMAR5 | ticker | menos buscados | 99,5% | 1,7 |
