# Design: Contrato de interface da feature (`mega_brain/contract.py`)

## Contexto

Etapa 2 do projeto ADFS (Desafio Quant AI 2026 — Itaú Asset): síntese de features via
LLM + RAG + DSPy/MIPRO. Contexto completo em `.claude/etapa_2.md`.

Esta etapa tem 8 passos (seção 9 do doc de contexto). Este design cobre **só o passo 1**:
a assinatura fixa da função de feature — decisão que trava tudo que vem depois (base de
conhecimento, pipeline de validação, scoring, as duas rotas de geração). Cada passo
seguinte terá seu próprio ciclo brainstorm → spec → plano.

A pasta raiz da etapa é `mega_brain/` (já existia vazia no projeto, criada pelo usuário
antes desta sessão; substitui o nome `etapa2/` sugerido no doc de contexto).

## Decisões

### 1. Formato do painel

Um único `pd.DataFrame` em **long format**, com `MultiIndex (ativo, data)` e todas as
colunas disponíveis já mescladas (preço/volume/fundamentos, trends por categoria, macro
— macro fica broadcast, repetido por ativo). Alternativa considerada e descartada: dict
de DataFrames wide (um por campo, convenção de bibliotecas de alpha factors como
WorldQuant 101/alphalens) — mais idiomático para fórmulas cross-sectionais, mas exige que
a LLM memorize múltiplas chaves de dict; o long format único é mais simples de documentar
(um schema só) e de validar.

### 2. Assinatura da função

Nome fixo, sem introspecção:

```python
def compute_feature(panel: pd.DataFrame) -> pd.Series:
    ...
```

O harness faz `exec()` no código da candidata e chama `modulo.compute_feature(panel)`
diretamente. Se a função não existir com esse nome, é falha de validação com mensagem
clara — sinal de erro acionável para o loop do MIPRO.

### 3. Responsabilidade pela normalização cross-sectional

`compute_feature` retorna o **sinal econômico bruto** (ex.: `preco / media_movel - 1`),
sem normalizar. O harness aplica z-score cross-sectional por data automaticamente depois
de chamar a função, para todas as candidatas, nas duas rotas. Isso elimina uma classe de
erro (LLM esquecer de normalizar, normalizar com look-ahead, dividir por desvio zero) e
concentra essa lógica em um único lugar confiável em vez de N vezes em código gerado.

Alternativa descartada: exigir que a própria função termine com z-score/rank. Daria mais
controle à LLM, mas exigiria checagem estatística de que a normalização foi feita
corretamente, e abre espaço para bugs sutis (ex.: normalizar antes de tratar NaN).

### 4. Cobertura do índice de saída

`compute_feature` deve retornar uma `Series` cujo índice é **exatamente** `panel.index`
(mesmo `MultiIndex`, sem faltar nem sobrar linha). Onde não for possível calcular um valor
(ex.: `rolling(12)` nos primeiros 11 meses de uma série), a entrada correspondente deve
ser `NaN` — nunca omitida.

Razão: se cada candidata pudesse omitir linhas livremente, juntar N features numa matriz
única para a Etapa 3 exigiria `join`/`concat`, que reintroduz `NaN` de qualquer forma nas
linhas em que uma feature tem valor e outra não — só que de forma menos controlada. Com
índice completo, a checagem de "cobertura cross-sectional mínima" (regra do projeto) é
trivial (`resultado.notna().groupby(level='data').mean()`), e um índice incorreto vira um
`assert` imediato com mensagem específica, em vez de um bug silencioso.

O tratamento do `NaN` para fins de modelagem (imputar, descartar linha, deixar o
LightGBM/XGBoost lidar nativamente) é decisão da Etapa 3, não desta etapa — o contrato só
garante que a ausência de valor é representada de forma padronizada e previsível.

### 5. Justificativa econômica

Não vai dentro do docstring de `compute_feature`. É um campo estruturado **separado**,
devolvido junto com o código pela LLM:

- Structured Prompting: resposta da API com campos separados (ex.: JSON com `code` e
  `justificativa`).
- DSPy: `Signature` com `code: str = dspy.OutputField(...)` e
  `justificativa: str = dspy.OutputField(...)` como campos distintos.

Nenhum desses dois campos entra no `exec()` — só `code` é executado.

### 6. Dados de preço/volume/fundamentos (Economática)

Este projeto é de backtest, não de produção — não há pipeline de atualização automática
desses dados. O usuário extrai o CSV da Economática manualmente e o adiciona ao repo mais
perto do momento de uso (não agora). O contrato de `compute_feature` é agnóstico a isso:
ele recebe o painel já pronto, então quando esse CSV existir, ele só precisa entrar no
script de merge do painel (passo futuro, junto da base de conhecimento) — nenhuma
decisão deste design depende de esse dado já existir.

## Arquitetura

Módulo `mega_brain/contract.py`, compartilhado pelas duas rotas de geração. Expõe:

- **Convenção documentada** (não uma classe abstrata) do que é uma candidata válida: um
  módulo Python com uma função `compute_feature(panel: pd.DataFrame) -> pd.Series`.
- **`normalizar_cross_sectional(raw: pd.Series) -> pd.Series`** — z-score por data
  (`groupby(level='data')`); quando o desvio padrão de uma data é zero, a saída daquela
  data fica `NaN` (não `inf`).
- **`validar_formato_saida(resultado: pd.Series, panel: pd.DataFrame) -> None`** —
  valida que `resultado` é uma `Series` cujo índice é exatamente `panel.index`; lança
  `ValueError` com mensagem específica caso contrário (índice não bate vs. tipo errado
  são mensagens diferentes).
- **`CandidateMetadata`** — `dataclass` com `code: str`, `justificativa: str`,
  `rota: Literal["structured", "dspy"]`. Campos de score/aceitação **não** entram aqui —
  isso é decisão do passo de scoring (seção 9, passo 4), fora do escopo deste design.

### Ordem de execução

1. `raw = compute_feature(panel)`
2. `validar_formato_saida(raw, panel)` — se falhar, candidata é rejeitada aqui, antes de
   normalizar. Validar antes de normalizar evita mascarar um índice errado (ex.:
   `groupby(level='data')` silenciosamente ignorando linhas fora do índice esperado).
3. `resultado = normalizar_cross_sectional(raw)` — só roda se o passo 2 passou.

## Testes

Sem depender de dado real da Economática (que ainda não existe no repo) — usa painel
sintético como fixture: 2-3 ativos × 4-5 datas, `MultiIndex (ativo, data)`, colunas fake
(ex.: `preco`, `trends_empresa`).

- `normalizar_cross_sectional`:
  - caso normal: z-score por data bate com cálculo manual.
  - caso de borda: todos os ativos com o mesmo valor bruto num mês (`std == 0`) não gera
    `inf` — gera `NaN` só naquela data.
- `validar_formato_saida`:
  - índice correto → não lança nada.
  - índice faltando uma linha → lança `ValueError` com mensagem específica sobre índice.
  - retorno é `DataFrame` em vez de `Series` → lança `ValueError` com mensagem específica
    sobre tipo.

## Fora de escopo (deste design)

- Construção/merge do painel real a partir de `data/raw/*` + CSV da Economática
  (passo 2 — base de conhecimento / `schema.md`).
- Pipeline de validação completo: compila sem erro, respeita schema, point-in-time
  (sem look-ahead), redundância com candidatas já aceitas (passo 3).
- Função de scoring in-sample (IC de Spearman + Sharpe) (passo 4).
- Template de Structured Prompting e chamada da API (passo 5).
- Signature e loop de compilação do DSPy/MIPRO (passo 6).
