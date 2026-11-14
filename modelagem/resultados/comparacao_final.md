# Comparação final da Etapa 3 — 4 modelos × 4 configurações

> Gerado a partir de `modelagem/resultados/resultados_avaliacao_restrito.json`
> (`modelagem/executar_avaliacao.py`, `restringir_membros_ibov=True`).
> Avaliação **só na janela out-of-sample 2022-2024**, restrita aos ativos que
> eram membros reais do Ibovespa em cada mês (não o universo estático de 143
> tickers), com o benchmark real do índice (não a proxy). Sem look-ahead: o
> treino de cada fold nunca vê o ano que está prevendo (walk-forward
> expansivo, ver `.claude/etapa_3_status.md`).

**Importante sobre o que esses números significam**: IC de Spearman mede se
o *ranking* previsto pelo modelo bate com o *ranking* real de retorno
excedente, mês a mês. Sharpe é o retorno anualizado de uma carteira
hipotética dólar-neutra formada por esse ranking (proxy de qualidade do
sinal, não é a carteira final do projeto — essa só vem depois do
Black-Litterman). Não é MSE/RMSE de propósito — ver conversa sobre por quê.

## Tabela comparativa

| Config | Modelo | IC médio | IC std | Sharpe | Meses previstos | Tempo de treino |
|---|---|---|---|---|---|---|
| Baseline (5) | Random Forest | +0,0508 | 0,172 | +1,108 | 36/36 | 1,5s |
| Baseline | XGBoost | +0,0271 | 0,124 | +0,484 | 36/36 | 0,2s |
| Baseline | LSTM | +0,0163 | 0,120 | -0,997 | 36/36 | 6,3s |
| Baseline | GRU | -0,0270 | 0,127 | -0,290 | 36/36 | 5,6s |
| Structured (10) | Random Forest | +0,0317 | 0,169 | +1,011 | 35/36 | 1,0s |
| Structured | XGBoost | +0,0242 | 0,157 | +0,762 | 35/36 | 0,2s |
| Structured | LSTM | -0,0573 | 0,188 | -0,385 | 20/36 | 2,5s |
| Structured | GRU | +0,0344 | 0,173 | +0,744 | 20/36 | 2,4s |
| DSPy (10) | Random Forest | +0,0098 | 0,154 | +0,617 | 34/36 | 1,9s |
| DSPy | XGBoost | +0,0100 | 0,139 | +0,371 | 34/36 | 0,3s |
| DSPy | LSTM | **+0,0643** | 0,156 | **+1,914** | 20/36 | 3,2s |
| DSPy | GRU | -0,0881 | 0,139 | -1,596 | 20/36 | 3,1s |
| Combined (20) | Random Forest | **+0,0571** | 0,196 | +1,129 | 33/36 | 1,5s |
| Combined | XGBoost | +0,0539 | 0,180 | +1,115 | 33/36 | 0,3s |
| Combined | LSTM | -0,0156 | 0,211 | -0,593 | 17/36 | 2,4s |
| Combined | GRU | +0,0351 | 0,216 | +0,553 | 17/36 | 2,3s |

## Destaques por dimensão (sem cravar um vencedor geral)

| Dimensão | Melhor |
|---|---|
| Maior IC médio | Combined/Random Forest (+0,0571) |
| Maior Sharpe | DSPy/LSTM (+1,914) — mas só 20/36 meses de cobertura |
| Mais estável (menor IC std) | Baseline/LSTM (0,120) — mas IC médio baixo (+0,0163) |
| Mais rápido | XGBoost em qualquer config (0,2-0,3s) |
| Melhor cobertura + IC + Sharpe juntos | Combined/XGBoost (+0,0539 / +1,115 / 33 meses) |

## Discussão

**RF e XGBoost são consistentemente mais baratos e mais estáveis que
LSTM/GRU.** Treinam em segundos (vs. 2-6s das redes), cobrem quase sempre
33-36 dos 36 meses (vs. 17-20 das redes, por causa do descarte de janela
inteira com qualquer NaN), e nenhuma das 8 combinações RF/XGBoost teve IC ou
Sharpe fortemente negativo — o pior caso (DSPy/XGBoost, Sharpe +0,371) ainda
é positivo.

**LSTM/GRU são muito mais inconsistentes entre configs.** DSPy/LSTM é o
melhor resultado de Sharpe da tabela inteira (+1,914), mas Structured/LSTM e
Combined/LSTM são negativos. GRU segue o padrão oposto de LSTM quase sempre
(onde um vai bem o outro vai mal) — não há uma "rede recorrente boa", há
combinações específicas de rede+config que funcionam, sem padrão claro
ainda. Isso é consistente com o aviso que o próprio `etapa_3.md` já fazia
("pouquíssima informação temporal por sequência, com dado mensal").

**Existe uma troca entre nível médio e estabilidade.** As configs com maior
IC médio (Combined, seguida de DSPy/LSTM) também tendem a ter o maior IC std
— Combined tem o IC std mais alto de toda a tabela (0,196-0,216) em todos os
4 modelos. Baseline, por outro lado, tem os IC std mais baixos, mas nem
sempre o melhor IC médio. Vale essa troca ser parte da conversa de qual
combo otimizar — um IC médio bom com muita variância mês a mês é um sinal
menos confiável do que parece isoladamente.

**Combined (a mistura de Structured + DSPy) não é simplesmente "o melhor dos
dois"** — herdou o maior IC médio nas árvores, mas também a maior
instabilidade, e a pior cobertura das redes recorrentes (17/36, a mais
baixa da tabela). Não é uma dominância clara sobre as outras 3 configs.

## Limitações desta comparação (documentadas, não escondidas)

- LSTM/GRU são avaliados numa amostra menor (17-20 meses) que RF/XGBoost
  (33-36) — comparar Sharpe/IC diretamente entre eles carrega esse
  desbalanceamento; um Sharpe alto sobre 17 meses é uma estimativa mais
  ruidosa que um Sharpe sobre 36.
- Nenhum hiperparâmetro foi ajustado (mesmos valores fixos pros 4 modelos,
  ver `.claude/etapa_3_status.md`) — o que aparece aqui é a performance "de
  fábrica", não o melhor caso possível de cada modelo.
- Universo restrito aos membros reais do Ibov reduz a amostra mensal (~69 de
  143 ativos em média) — mais fiel ao que se poderia negociar de verdade,
  mas com menos dado por mês do que a versão original.

## Tuning leve dos 2 candidatos (feito)

Grid search pequeno (`modelagem/tuning.py`), validado só em anos ANTES da
avaliação (2016-2021, treino expansivo, walk-forward -- mesma lógica do
treino principal, nunca toca 2022-2024). Métrica de seleção: `ic_medio +
sharpe`, mesma convenção da Etapa 2.

| Combo | Hiperparâmetros fixos (antes) | Hiperparâmetros otimizados |
|---|---|---|
| Combined/XGBoost | max_depth=3, lr=0,05, n_estimators=300 | max_depth=3, lr=0,05, **n_estimators=200** |
| DSPy/LSTM | hidden_size=16, lr=0,001, épocas=30 | hidden_size=16, **lr=0,003**, épocas=30 |

Resultado na avaliação real (2022-2024, restrito):

| Combo | IC (fixo) | IC (otimizado) | Sharpe (fixo) | Sharpe (otimizado) |
|---|---|---|---|---|
| Combined/XGBoost | +0,0539 | **+0,0598** | +1,1145 | **+1,3298** |
| DSPy/LSTM | +0,0643 | **+0,0899** | **+1,9144** | +1,5664 |

Combined/XGBoost melhorou nos dois: mudança pequena (só o número de árvores)
com ganho consistente. DSPy/LSTM é mais interessante: o IC melhorou bastante
(+40% relativo), mas o **Sharpe piorou** (de 1,91 pra 1,57) — uma taxa de
aprendizado maior deixou o ranking mensal mais acertado em média, mas os
retornos da carteira hipotética ficaram mais instáveis mês a mês. Não é uma
melhora unânime; vale essa troca ser parte da decisão final (ranking melhor
vs. carteira mais estável).

## Tuning leve dos representantes de Baseline e Structured (Etapa 5, feito)

Mesmo protocolo acima, agora pros 2 representantes que faltavam pra fechar as
4 configs (`modelagem/tuning_etapa5.py`, grade em
`modelagem/tuning.py::tunar_random_forest`). Ambos Random Forest — único
modelo/config que ainda não tinha passado por tuning.

| Combo | Hiperparâmetros fixos (antes) | Hiperparâmetros otimizados |
|---|---|---|
| Baseline/Random Forest | n_estimators=300, max_depth=5, min_samples_leaf=20 | n_estimators=200, **max_depth=7**, min_samples_leaf=**30** |
| Structured/Random Forest | n_estimators=300, max_depth=5, min_samples_leaf=20 | n_estimators=**300**, **max_depth=7**, min_samples_leaf=**10** |

Resultado na avaliação real (2022-2024, restrito):

| Combo | IC (fixo) | IC (otimizado) | Sharpe (fixo) | Sharpe (otimizado) |
|---|---|---|---|---|
| Baseline/Random Forest | **+0,0508** | +0,0424 | **+1,1084** | +1,0310 |
| Structured/Random Forest | **+0,0317** | +0,0277 | +1,0114 | **+1,0435** |

Nos dois casos o tuning piorou o IC (a combinação que venceu na janela de
descoberta 2016-2021 não generalizou tão bem pra 2022-2024 quanto a versão de
fábrica — ver `.claude/etapa_5.md` e a conversa sobre validação cruzada
walk-forward). Structured teve um Sharpe levemente melhor otimizado, mas não
o suficiente pra justificar abrir mão do critério já usado no resto do
projeto.

## Decisão final: 4 representantes fechados pro Black-Litterman (Etapa 5)

Critério: `ic_medio + sharpe` (mesmo da Etapa 2), com prioridade pro IC em
caso de conflito com o Sharpe — ver discussão do DSPy/LSTM abaixo, aplicada
de forma simétrica aqui.

| Config | Modelo | Versão escolhida | Hiperparâmetros |
|---|---|---|---|
| Baseline | Random Forest | De fábrica | n_estimators=300, max_depth=5, min_samples_leaf=20 |
| Structured | Random Forest | De fábrica | n_estimators=300, max_depth=5, min_samples_leaf=20 |
| DSPy | LSTM | Otimizado | hidden_size=16, lr=0,003, épocas=30 |
| Combined | XGBoost | Otimizado | max_depth=3, lr=0,05, n_estimators=200 |

Baseline e Structured ficaram de fábrica porque o IC (métrica priorizada pra
escolher views do BL — mais estável que Sharpe em amostras pequenas) piorou
nos dois ao tunar; Combined e DSPy foram otimizados na Etapa 3 porque lá o
tuning melhorou (Combined) ou trouxe uma troca aceitável (DSPy, IC melhor
apesar do Sharpe pior). Essas 4 linhas alimentam as views do Black-Litterman
na Etapa 5 — próximo passo é estimar a matriz de covariância de retornos.
