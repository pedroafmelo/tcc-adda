# Consolidação da Etapa 2 (v2) — benchmark real do Ibovespa

> v2 desta consolidação: recomputa IC/Sharpe das 60 candidatas do manifest
> usando o retorno excedente contra o Ibovespa **real**
> (`runner.calcular_retorno_futuro_real`), em vez da proxy (média simples do
> universo) usada em `consolidacao.md` (v1). Painel usado já inclui a
> correção de defasagem de publicação do IPCA/IGP-M (ver achado 4 da
> Etapa 5). Gerado a partir de `mega_brain/candidates/manifest_v2.jsonl`.
> v1 (`manifest.jsonl`/`consolidacao.md`) preservado, sem alterações.

## O que muda e o que não muda

- **IC de Spearman é matematicamente invariante ao benchmark**: correlação
  de posto não muda com um deslocamento aditivo igual pra todo mundo no
  mês — confirmado, o IC bate exatamente igual nas 60 candidatas entre v1 e
  v2.
- **Sharpe não é exatamente invariante em dado real** — só seria se o
  conjunto de ativos com feature válida fosse idêntico ao conjunto com
  retorno válido em todo mês. Na prática há descasamentos residuais (cortes
  de outlier, `NaN` por falta de histórico), e isso interage diferente com
  cada benchmark. O efeito é pequeno na maioria dos casos mas não nulo:
  variou de ~0,0004 até 0,4507 (a maior mudança foi na pior feature de toda
  a Etapa 2 — "atenção bruta do Trends", de -2,03 para -1,58).
- **Impacto na seleção Top-10**: Structured ficou idêntico (mesmas 10
  candidatas). DSPy trocou uma: **id=51 saiu, id=54 entrou**.

## Tabela comparativa (v2)

| Config | n | IC médio | IC mediano | Sharpe médio | Sharpe mediano |
|---|---|---|---|---|---|
| Baseline | 5 | +0,0229 | +0,0194 | -0,0194 | -0,0176 |
| Structured | 10 | +0,0082 | +0,0051 | +0,4998 | +0,3760 |
| DSPy | 10 | +0,0226 | +0,0267 | +0,7728 | +0,6106 |
| Combined | 20 | +0,0154 | +0,0156 | +0,6363 | +0,5761 |

(v1, pra comparação: Baseline Sharpe médio -0,1060; Structured +0,4333;
DSPy +0,7690; Combined +0,6011 — o IC médio de cada config não muda.)

## Melhor e pior de cada config (por `ic_medio + sharpe`)

| Config | Melhor | IC / Sharpe | Pior | IC / Sharpe |
|---|---|---|---|---|
| Baseline | Size (log valor de mercado, invertido) | +0,0359 / +0,9914 | Atenção bruta do Trends (sem transformação) | -0,0299 / -1,5768 |
| Structured | id=7 — aceleração de atenção × fluxo estrangeiro | +0,0251 / +1,2394 | id=26 — choque de aversão a risco × porte | -0,0083 / +0,2032 |
| DSPy | id=52 — alavancagem × choque cambial | +0,0696 / +1,5468 | id=54 — atenção idiossincrática vs. aversão a risco | -0,0079 / +0,2466 |
| Combined | id=52 (mesma do DSPy) | +0,0696 / +1,5468 | id=26 (mesma do Structured) | -0,0083 / +0,2032 |

**O melhor de Structured trocou de id=23 (v1) pra id=7 (v2)** — não por
causa do benchmark em si (o IC de id=23 não mudou nada). id=7 é a candidata
que usa `fluxo_estrangeiro` como insumo, e essa coluna foi diretamente
afetada pela correção de defasagem de publicação (Etapa 5, achado 4) — já
era conhecida como a única candidata do Top-10 original impactada por
aquele fix. id=23 continua no Top-10, só deixou de ser a primeira colocada.

## O que trocou no Top-10 do DSPy: id=51 sai, id=54 entra

As duas ficavam na borda inferior do Top-10 original (soma `ic+sharpe` mais
baixa do grupo) — a troca de benchmark empurrou **id=51** (receita real vs.
volume financeiro negociado — "momentum fundamentalista com transmissão
defasada pro fluxo") pra fora, e trouxe **id=54** (busca pelo ticker vs.
busca por termos de aversão a risco, isolando atenção idiossincrática de
pânico generalizado) pra dentro. As duas são candidatas de convicção baixa
(Sharpe ~0,19–0,25, perto do corte) — não é uma mudança que reabre a
discussão qualitativa já feita sobre DSPy ser mais diverso que Structured
(id=54 continua sendo uma combinação entre duas categorias de atenção do
Trends, não introduz um canal de dado novo).

## Próximos passos

Essas 4 configurações, com o benchmark agora padronizado, alimentam a
Etapa 3 (previsão de retornos) e a Etapa 5 (Black-Litterman) — ambas também
sendo re-rodadas com o Ibovespa real como alvo de treino e avaliação, no
lugar da proxy.
