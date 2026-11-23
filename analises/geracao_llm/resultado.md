# Geração de features por LLM — registro

Modelo: `claude-sonnet-5` (API da Anthropic) nas duas rotas; execução em 21/11/2026.
Meta de 30 aceitas por rota e rodada (teto de 90 tentativas). Pontuação na descoberta (2019–2021), só membros.
Custo: Structured estimado pelos tokens (US$ 2 / US$ 10 por milhão, entrada/saída; sem a leitura de cache);
DSPy pelo custo informado pela API (litellm). A compilação MIPRO da rodada 2 caiu por falta de crédito e foi
refeita: as chamadas da tentativa interrompida não foram registradas, então o custo real é um pouco maior.

| rota | rodada | tentativas | aceitas | rej. cobertura | rej. redundância | rej. look-ahead | rej. erro de execução | chamadas LLM | tokens entrada | tokens saída | custo US$ | IC médio (aceitas) | Sharpe médio (aceitas) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dspy | 1 | 31 | 30 | 1 | 0 | 0 | 0 | 75 | 1240597 | 358688 | 6,07 | 0,0021 | 0,124 |
| dspy | 2 | 30 | 30 | 0 | 0 | 0 | 0 | 52 | 860942 | 247481 | 4,20 | -0,0039 | -0,121 |
| structured | 1 | 37 | 30 | 3 | 1 | 1 | 2 | 37 | 103100 | 66783 | 0,87 | -0,0047 | -0,282 |
| structured | 2 | 40 | 30 | 10 | 0 | 0 | 0 | 40 | 105572 | 74155 | 0,95 | 0,0024 | -0,109 |

**Total:** 138 tentativas, 120 aceitas, 204 chamadas, custo registrado ≈ US$ 12,09.
