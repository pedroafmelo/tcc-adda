# Experimento — dispersão cross-sectional do Ibovespa como 9ª candidata

> Não substitui o resultado oficial da Etapa 4 (`regime_final.*`) — só compara. Feature nova:
> `dados.calcular_dispersao_ibov()`, desvio-padrão do retorno mensal entre os membros REAIS
> do Ibovespa (via `peso_ibov`), sem depender de fonte externa (VXEWZ descartado — Yahoo
> Finance só tem histórico desde jun/2023, e não achamos alternativa no Economática).

## Resultado com os mesmos hiperparâmetros oficiais (K=2, `jump_penalty=5`, `max_feats=4`)

`dispersao_ibov` entra com peso baixo (0,062, abaixo de `vol_mercado_nefin` e `ipca`) e **não
muda nenhum mês** do regime identificado (0 de 143 no treino, 0 de 36 na avaliação) — nessa
configuração, o sinal de VIX já domina tanto que a dispersão soma pouco.

## Buscando um `jump_penalty` onde a dispersão pese mais

| `jump_penalty` | Peso de `dispersao_ibov` | Peso de `vix` | Caminho de regime |
|---|---|---|---|
| 2 | **0,922** (dominante) | 0,165 | Muito ruidoso — vários blocos de 1 mês só, parece ajustar ruído, não regime de verdade |
| 3 | 0,080 | 0,990 | Volta ao padrão dominado por VIX; só um blip de 2 meses (ago-set/2015) perto da crise |
| 5 (oficial) | 0,062 | 0,990 | Sem mudança nenhuma |

**Achado (misto, não uma vitória limpa)**: `dispersao_ibov` de fato destaca meses reais de
estresse doméstico quando olhada isoladamente (topo da série bruta: mar/2021 — crise
Petrobras/troca de CEO —, vários meses de 2016 — crise fiscal/impeachment —, out/2018 —
eleição —, mar-abr/2020 — Covid). Mas com só 2 estados, o modelo só consegue dar peso alto a
ela trocando pra um `jump_penalty` baixo o suficiente pra virar uma solução instável/barulhenta
(quase um estado por mês) — não dá pra "ligar" o sinal doméstico sem pagar esse preço com K=2.

## Hipóteses não testadas (por escopo, não por serem ruins)

- **K=3**: um terceiro estado poderia isolar "estresse doméstico" (dispersão alta, VIX normal)
  de "estresse global" (VIX alto) sem forçar o modelo a escolher entre os dois com só 2
  estados — parece a explicação mais provável do porquê K=2 não conseguiu acomodar os dois
  sinais ao mesmo tempo.
- **Suavizar `dispersao_ibov`** (ex.: EWMA de alguns meses) antes de entrar no modelo, já que a
  versão bruta (desvio-padrão de 1 mês só) pode ser ruidosa demais mês a mês pro jump penalty
  "confiar" nela sem precisar de um λ baixo.

## Conclusão desta rodada

Não incorporado ao resultado oficial — fica documentado como pista promissora, mas não uma
correção definitiva da limitação "VIX domina/sinal majoritariamente global" registrada em
`.claude/etapa_4_status.md`.
