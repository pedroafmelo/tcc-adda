# Status da Etapa 2 (ADFS) — checkpoint 2026-07-22

> Documento de retomada. Se a conversa com o Claude for perdida (reinício de PC,
> nova sessão), cole este arquivo inteiro como contexto — junto com
> `.claude/etapa_2.md` (o doc original da etapa) — pra continuar do mesmo ponto.

## Onde estamos: passos 1-5 completos e testados; passo do painel real em andamento

Ordem de trabalho é a da seção 9 de `.claude/etapa_2.md`. Raiz do código:
`mega_brain/` (não `etapa2/` como o doc original sugeria — decisão tomada no
início desta sessão).

Rodar tudo: `uv run pytest tests/mega_brain/ -v` → **33 passed** (última checagem).

## O que já está pronto

### Passo 1 — Contrato (`mega_brain/contract.py`)
- `CandidateMetadata` (dataclass frozen: `code`, `justificativa`, `rota`)
- `normalizar_cross_sectional(raw) -> pd.Series` — z-score por data; `std==0` ou
  indefinido vira `NaN`, nunca `inf`
- `validar_formato_saida(resultado, panel) -> None` — índice tem que bater
  exatamente com `panel.index`; senão `ValueError` (dois tipos de erro: tipo
  errado vs. índice errado)
- Testes: `tests/mega_brain/test_contract.py` (6 testes)

**Decisões de contrato fixadas** (não rediscutir):
- `compute_feature(panel: pd.DataFrame) -> pd.Series`, nome fixo
- Painel: long format único, `MultiIndex (ativo, data)`
- `compute_feature` retorna sinal **bruto**; harness normaliza depois, sempre
- Índice de saída cobre 100% de `panel.index`, `NaN` onde não dá pra calcular
  (nunca omitir linha)
- Justificativa é campo separado (não vai no docstring nem no código executado)

Spec e plano formais: `docs/superpowers/specs/2026-07-20-mega-brain-feature-contract-design.md`
e `docs/superpowers/plans/2026-07-20-mega-brain-feature-contract.md`.

### Passo 2 — Base de conhecimento (`mega_brain/knowledge_base/`)
- `schema.md` — schema do painel (ver seção "Schema real do painel" abaixo,
  já reflete os dados reais, não mais o "pendente" original)
- `glossario_economico.md` — leitura econômica de cada categoria de atenção
  (empresa/ticker/setor/macro), base em Da/Engelberg/Gao "In Search of Attention"
- `restricoes_tecnicas.md` — regras inegociáveis (sem look-ahead, libs
  permitidas: pandas/numpy/math/scipy/statsmodels, normalização é do harness)

### Passo 3 — Validação (`mega_brain/validation.py`)
- `executar_candidata(code, panel)` — exec em namespace restrito (`BUILTINS_SEGUROS`
  + pd/np/math/sp/sm), chama `compute_feature(panel)`
- `checar_sem_lookahead_estatico(code)` — AST: proíbe `import`, `shift` negativo,
  `rolling(center=True)`, chamadas perigosas (`open`, `eval`, etc.)
- `checar_sem_lookahead_empirico(code, panel, resultado_completo, meses_truncar=6)` —
  roda de novo num painel truncado; compara com `pd.testing.assert_series_equal`
  nas datas em comum (pega bug que a análise estática não pega, ex.: normalizar
  contra o máximo histórico da série inteira)
- `checar_cobertura_minima(resultado, limiar=0.5)` — fração global de `NaN`
- `checar_redundancia(resultado_normalizado, aceitas_normalizadas, limiar_corr=0.95)` —
  Spearman + `abs()` (correlação negativa forte também é redundante)
- `validar_candidata(code, panel, aceitas_normalizadas)` — amarra tudo na ordem:
  estático → executar → formato → empírico → cobertura → normalizar → redundância
- Testes: `tests/mega_brain/test_validation.py` (23 testes)

### Passo 4 — Scoring (`mega_brain/scoring.py`)
- `ScoreCandidata` (dataclass: `ic_medio`, `sharpe`)
- `calcular_ic_spearman(feature_normalizada, retorno_futuro, minimo_ativos=5)` —
  IC mensal (Spearman) via `groupby('data').apply`, descarta mês com <5 ativos válidos
- `calcular_sharpe_carteira(feature_normalizada, retorno_futuro)` — peso = z-score
  da própria feature (dólar-neutro por construção, sem decis), `sum(min_count=1)`
  pra não confundir "sem dado" com retorno zero
- `pontuar_candidata(...)` — amarra as duas
- Testes: `tests/mega_brain/test_scoring.py`

**Decisão importante**: essas métricas são só filtro/feedback da Etapa 2 — não
alimentam o Black-Litterman (Etapa 5) diretamente. Cadeia completa:
Etapa 2 (seleciona feature) → Etapa 3 (prevê retorno) → Etapa 4 (regime) →
Etapa 5 (Black-Litterman).

### Passo 5 — Structured Prompting (`mega_brain/structured_prompting.py`)
- `construir_prompt_sistema()` — concatena os 3 docs da KB + instrução da tarefa
- `gerar_candidata(client, justificativas_aceitas)` — uma chamada = uma candidata;
  `client` injetado (testável sem API real); saída forçada via
  `output_config.format` (json_schema: `code`+`justificativa`); mensagem do
  usuário lista justificativas já aceitas pra evitar repetição (rede de
  segurança: `checar_redundancia`)
- Modelo: **`claude-sonnet-5`** (decisão: custo, já que é geração em lote),
  `thinking: adaptive`, `effort: medium`, `max_tokens=4096`,
  `cache_control` no system prompt (é fixo entre chamadas — cacheável)
- **Testado com chamada real da API** — funcionou ponta a ponta, gerou uma
  feature real usando `trends_ticker`/`trends_empresa`/`trends_macro_crise`,
  passou em `validar_candidata` (com painel sintético nesse teste, não o real)
- Testes: `tests/mega_brain/test_structured_prompting.py` (mockado, sem custo)
- Dependência `anthropic` adicionada via `uv add anthropic`

## Correção crítica na Etapa 1 (feita nesta sessão)

Bug descoberto: bancos (ITUB4, BBDC4, BBAS3, SANB11, BPAC11) estavam excluídos
do universo **desde o início** — filtro de setor financeiro aplicado na hora de
exportar do Economática (fora do código Python, não visível em nenhum `.py`).
Isso afetava até os termos de busca do Trends.

**Já corrigido**:
1. `acoes_completo.csv` e `composicao_ibov.csv` re-exportados sem o filtro
2. `ativos_ibov.csv` regenerado (célula do `coleta_dados.ipynb`: interseção de
   `acoes_completo` com tickers que já estiveram no Ibovespa desde 2015)
3. `universo_ibovespa.csv` regenerado via `uv run python -m data_extraction.build_universo`
   → **143 ativos** (era 134)
4. Trends re-rodado via `uv run python -m data_extraction.trends` — retomou
   pelo cache, só buscou os termos novos (bancos), mesma janela 2010→hoje

**Cuidado ao investigar arquivo específico**: `grep` deu falso-negativo nesta
sessão pro arquivo `fundamentos.csv` (14MB) — confundiu "banco ausente" com
"banco presente mas grep falhou". Preferir Python (`Path.read_text` +
`.count()`/`splitlines()`) pra conferir presença de dado em arquivo grande,
não confiar cegamente em `grep` neste ambiente.

## Dados de preço/volume/fundamentos — já extraídos e confirmados

Local: `data/raw/preco_volume_fundamentos/`

- **`preco_volume.csv`** — mensal, formato `"Jan-2008"` (meses PT-BR
  abreviados: Jan,Fev,Mar,Abr,Mai,Jun,Jul,Ago,Set,Out,Nov,Dez). Colunas:
  `Fechamento|ajust p/ prov|Em moeda orig` (preço **ajustado**), `Volume$`,
  `Q Negs`. Já cobre todos os ativos incluindo bancos (223 linhas cada).
  Encoding: `latin1` (não utf-8 — headers vêm com mojibake se ler errado).

- **`fundamentos.csv`** — trimestral, `Data` no formato `"1T2009"` etc., mas
  tem coluna `Data do Bal| consolid:sim*` já com a data real de fim de
  trimestre (ex.: `2009-03-31`). **Coluna chave**: `DtDvlg(DesApr)| consolid:sim*`
  — data de divulgação real (mediana de lag: 44 dias vs. `Data do Bal`, bate
  com prazo de ITR). Cobertura ~100% em 2015-2024 (janela do projeto), 88,7%
  pros bancos. **Tem outlier de ~3000 dias de lag em alguma linha** — tratar
  com fallback (`Data do Bal + 90 dias`) quando `DtDvlg` estiver vazio OU o
  lag calculado for > 200 dias (sinal de dado suspeito).
  Colunas de indicador a manter (nomes limpos a definir no código):
  P/L, P/VPA, ROE (`RenPat(med)`), Margem Líquida, DL/PL, Receita,
  Valor Mercado (proxy de tamanho).

**Cuidado com bancos em `divida_liquida_patrimonio`**: métrica de alavancagem
não é comparável entre banco e não-banco (depósito não é "dívida" no mesmo
sentido). Decisão: extrair igual pra todo mundo primeiro; **conferir os
valores reais pros 5 bancos antes de confiar** — se vier proporção normal,
mantém; se vier outlier absurdo (ex.: 15x), zera só pra ativos do setor
financeiro. Ainda não foi feita essa checagem com os dados finais.

## Schema real do painel (já confirmado com dados reais)

```
MultiIndex: (ativo, data) — mensal, dia 1 do mês (mesma convenção do Trends)

trends_empresa, trends_ticker, trends_setor      (via ticker_ativo/termo_setorial)
trends_macro_selic, trends_macro_inflacao, trends_macro_dolar,
trends_macro_crise, trends_macro_recessao, trends_macro_juros  (broadcast)
cdi, selic_diaria, selic_meta, usd_brl_ptax, ipca, igpm         (broadcast, "último valor do mês")
vix                                                              (broadcast, "último valor do mês")
preco, volume_financeiro                                        (via preco_volume.csv)
p_l, p_vpa, roe, margem_liquida, divida_liquida_patrimonio,
receita_liquida, valor_mercado                                  (via fundamentos.csv, merge_asof point-in-time)
```

Setor: `termo_setorial` bate exatamente com os termos `categoria=='setor'` do
Trends — única exceção, CRUZ3 não tem `termo_setorial` cadastrado (fica `NaN`
ali, sem problema, é 1 ativo só).

## EM ANDAMENTO — `mega_brain/painel.py`

Usuário está escrevendo `construir_painel()` sozinho (pediu pra tentar antes
de eu revisar/testar/corrigir). Estado atual: só esqueleto, funções vazias
(`load_trends`, `load_macro`, `load_vix`, `load_preco_volume`,
`load_fundamentos`, `construir_painel` — todas `pass`).

**Design combinado (não mudar sem rediscutir)**:
- Eixo de datas: derivado dos dados, não fixo no código. Início = primeira
  data do Trends (fonte mais restritiva). Fim = mínimo entre o último mês
  completo de cada fonte. Todo mês normalizado pro dia 1 do mês na hora de
  indexar — mesmo quando o "valor" escolhido for de outro dia (ex.: "último
  valor do mês" de uma série diária), o **rótulo** da linha final é sempre
  dia 1.
- Trends: pivot por categoria — empresa/ticker via `ticker_ativo`; setor via
  `termo_setorial`; macro vira `trends_macro_<termo sem acento>`, broadcast.
- Macro/VIX: resample "último valor do mês", broadcast pra todos os ativos.
- Preço/volume: parsear `"Jan-2008"` (dict de mês PT-BR → número), `"-"` vira
  `NaN`, `encoding="latin1"`.
- Fundamentos: `pd.merge_asof` por ativo, ordenado por data de disponibilidade
  (`DtDvlg`, fallback pra `Data do Bal + 90 dias` se vazio ou lag > 200 dias),
  `direction="backward"` — pra cada mês do painel, pega o fundamento mais
  recente já disponível naquele mês.

**Próximo passo assim que o usuário retomar**: revisar o que ele escreveu,
escrever os testes com os dados reais (não sintéticos, já que temos os
arquivos de verdade agora), corrigir bugs, confirmar que bate com o
`schema.md`.

## Pendente (ordem original, seção 9 de `etapa_2.md`)

1. ~~Contrato~~ ✅
2. ~~Base de conhecimento~~ ✅
3. ~~Validação~~ ✅
4. ~~Scoring~~ ✅
5. ~~Structured Prompting~~ ✅ (falta só "fechar o laço": gerar N candidatas
   com o painel real → validar → pontuar → salvar em `candidates/` — formato
   de persistência ainda não decidido)
6. DSPy/MIPRO — não começado, precisa adicionar dependência `dspy-ai`
7. Rodar as duas rotas lado a lado, popular `candidates/`
8. Consolidar as 4 configurações (Baseline/Structured/DSPy/Combined)

## Preferências de colaboração (ver memória do Claude também)

- pt-BR em conversa e código (docstrings/comentários/logs)
- Guiar, não executar — mas flexível: às vezes o usuário pede pra tentar
  sozinho primeiro (como agora com `painel.py`), às vezes pede snippet direto.
  Testes: sempre o Claude escreve/roda (usuário confirmou isso explicitamente).
  Boilerplate/ETL mecânico: Claude pode escrever direto, avisando.
- Sem `Co-Authored-By` nos commits
- Prazo real da Etapa 2: 2026-07-21 (dois dias a partir de 2026-07-20) — já
  passou (hoje é 22), mas o ritmo normal (brainstorm completo, sem acelerar)
  foi mantido a pedido do próprio usuário, não é bloqueante.

## Git

Branch: `feature/data-extraction-adfs`. Commits desta sessão (mais recente
primeiro): Structured Prompting, Scoring, Validação, Base de conhecimento,
Contrato (scaffolding + normalização + validação de formato), spec+plano do
contrato. `painel.py` ainda não commitado (em progresso, não commitar pela
metade sem confirmar com o usuário).
