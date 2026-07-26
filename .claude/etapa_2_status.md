# Status da Etapa 2 (ADFS) — checkpoint 2026-07-25

> Documento de retomada. Se a conversa com o Claude for perdida (compactação,
> reinício, nova sessão), cole este arquivo inteiro como contexto — junto com
> `.claude/etapa_2.md` (o doc original da etapa) — pra continuar do mesmo ponto.

## Onde estamos: passos 1-5 completos e testados; painel real pronto; passo 6 (DSPy) em design

Ordem de trabalho é a da seção 9 de `.claude/etapa_2.md`. Raiz do código:
`mega_brain/` (não `etapa2/` como o doc original sugeria).

Rodar tudo: `uv run pytest tests/mega_brain/ -v` → **44 passed** (última checagem,
2026-07-25).

**Prazo real**: ~6 dias a partir de 2026-07-25 (~2026-07-31). Não é caso de
cortar escopo — seguir o plano completo (8 passos), só manter ritmo
consistente e o usuário vindo com frequência. Ver [[project-etapa2-prazo-hoje]].

## O que já está pronto

### Passo 1 — Contrato (`mega_brain/contract.py`)
- `CandidateMetadata` (dataclass frozen: `code`, `justificativa`, `rota`)
- `normalizar_cross_sectional(raw) -> pd.Series` — z-score por data; `std==0`
  ou indefinido vira `NaN`, nunca `inf`
- `validar_formato_saida(resultado, panel) -> None` — índice tem que bater
  exatamente com `panel.index`
- Testes: `tests/mega_brain/test_contract.py` (6 testes)

**Decisões de contrato fixadas** (não rediscutir):
- `compute_feature(panel: pd.DataFrame) -> pd.Series`, nome fixo
- Painel: long format único, `MultiIndex (ativo, data)`, mensal, dia 1 do mês
- `compute_feature` retorna sinal **bruto**; harness normaliza depois, sempre
- Índice de saída cobre 100% de `panel.index`, `NaN` onde não dá pra calcular
- Justificativa é campo separado (nunca no docstring nem no código executado)

Spec e plano formais: `docs/superpowers/specs/2026-07-20-mega-brain-feature-contract-design.md`
e `docs/superpowers/plans/2026-07-20-mega-brain-feature-contract.md`.

### Passo 2 — Base de conhecimento (`mega_brain/knowledge_base/`)
- `schema.md` — schema do painel real (ver seção abaixo), já com todas as
  fontes (trends, macro, vix, preço/volume, fundamentos, fluxo estrangeiro)
- `glossario_economico.md` — leitura econômica de cada categoria de atenção
- `restricoes_tecnicas.md` — regras inegociáveis (sem look-ahead, libs
  permitidas: pandas/numpy/math/scipy/statsmodels, normalização é do harness)

### Passo 3 — Validação (`mega_brain/validation.py`)
- `executar_candidata(code, panel)` — exec em namespace restrito
- `checar_sem_lookahead_estatico(code)` — AST: proíbe `import`, `shift`
  negativo, `rolling(center=True)`, chamadas perigosas
- `checar_sem_lookahead_empirico(code, panel, resultado_completo, meses_truncar=6)` —
  roda de novo num painel truncado, compara
- `checar_cobertura_minima(resultado, limiar=0.5)` — fração global de `NaN`
- `checar_redundancia(resultado_normalizado, aceitas_normalizadas, limiar_corr=0.95)` —
  Spearman + `abs()`
- `validar_candidata(...)` — amarra tudo: estático → executar → formato →
  empírico → cobertura → normalizar → redundância
- Testes: `tests/mega_brain/test_validation.py` (23 testes)

### Passo 4 — Scoring (`mega_brain/scoring.py`)
- `ScoreCandidata` (dataclass: `ic_medio`, `sharpe`)
- `calcular_ic_spearman(feature_normalizada, retorno_futuro, minimo_ativos=5)`
- `calcular_sharpe_carteira(feature_normalizada, retorno_futuro)` — peso =
  z-score da própria feature, `sum(min_count=1)`
- `pontuar_candidata(...)` — amarra as duas
- Testes: `tests/mega_brain/test_scoring.py`

**Decisão importante**: essas métricas são só filtro/feedback da Etapa 2 —
não alimentam o Black-Litterman (Etapa 5) diretamente. Cadeia: Etapa 2
(seleciona feature) → Etapa 3 (prevê retorno) → Etapa 4 (regime) → Etapa 5
(Black-Litterman).

### Passo 5 — Structured Prompting (`mega_brain/structured_prompting.py` + `mega_brain/runner.py`)
- `construir_prompt_sistema()` — concatena os 3 docs da KB + instrução da tarefa
- `gerar_candidata(client, justificativas_aceitas)` — uma chamada = uma
  candidata; saída forçada via `output_config.format` (json_schema)
- Modelo: **`claude-sonnet-5`**, `thinking: adaptive`, `effort: medium`,
  `max_tokens=4096`, `cache_control` no system prompt
- `runner.calcular_retorno_futuro(panel)` — retorno excedente = retorno do
  ativo no mês seguinte menos a média cross-sectional simples do universo
  (proxy do Ibovespa — simplificação conhecida, não extraímos o índice à parte)
- `runner.rodar_lote(n, client, panel, retorno_futuro)` — gera, valida,
  pontua **só na janela de descoberta** (ver seção de correção abaixo), salva
  em `mega_brain/candidates/manifest.jsonl` (JSON Lines, um registro por
  candidata: id, rota, code, justificativa, ic_medio, sharpe)
- **RODADO DE VERDADE**: 33 candidatas no manifest, 32 com score válido.
  Melhor até agora: IC≈0,044 (id=9), Sharpe≈0,92 (id=23) — na janela de
  descoberta corrigida (ver abaixo)
- Testes: `tests/mega_brain/test_structured_prompting.py`,
  `tests/mega_brain/test_runner.py`

### Painel real (`mega_brain/painel.py`) — COMPLETO
`construir_painel()` junta tudo no formato do contrato. **Testado com dado
real**: 143 ativos × 198 meses (2010-01 a 2026-06) = 28.314 linhas.

Fontes e regra de agregação mensal (a regra **depende da natureza da
variável**, não é uma regra única):
- **Trends**: pivot por categoria — `trends_empresa`/`trends_ticker` via
  `ticker_ativo`; `trends_setor` via `termo_setorial` (1 exceção: CRUZ3 sem
  termo, fica `NaN`); `trends_macro_<termo>` broadcast.
- **Taxa diária** (`cdi`, `selic_diaria`): **acumula/compõe no mês**
  (`prod(1+v/100)-1`) — não é média nem último valor, é composição de juros.
- **Nível/preço** (`selic_meta`, `usd_brl_ptax`, `vix`): último valor do mês.
- **Fluxo** (`volume_financeiro`, `fluxo_estrangeiro`): soma do mês.
- **Preço/volume** (`data/raw/preco_volume_fundamentos/preco_volume.csv`):
  já mensal, `encoding="latin1"`, preço **ajustado**.
- **Fundamentos** (`.../fundamentos.csv`): `merge_asof` point-in-time via
  `DtDvlg` (data de divulgação real, confirmada na plataforma do
  Economática; fallback `Data do Bal + 90 dias` se vazia ou lag > 200 dias
  — tem outlier de ~3000 dias na base, é erro de digitação na fonte, não
  do nosso código). Colunas: `valor_mercado`, `p_l`, `p_vpa`, `roe`,
  `margem_liquida`, `divida_liquida_patrimonio`, `receita_liquida`.
  **`divida_liquida_patrimonio` vem em % (confirmado na plataforma)** —
  valores além de `±500%` viram `NaN` (patrimônio líquido perto de zero
  explode a razão matematicamente; sem esse corte, contaminaria o z-score
  cross-sectional do mês inteiro pra qualquer feature que usasse a coluna).
- **Fluxo de capital estrangeiro** (`.../fluxo_de_capital_estrageiro.xlsx`,
  nome com esse typo mesmo): 12 abas (uma por ano), cabeçalho mesclado no
  Excel — lê por **posição** (col 1 = data, col 3 = fluxo líquido do dia),
  não por nome de coluna (não confiável). Datas implausíveis (ano 2105/2109,
  erro de digitação na fonte) descartadas com filtro `2015-01-01` a hoje.
  Só cobre 2015+, painel começa em 2010 → `NaN` nos ~5 anos iniciais.

Testes: `tests/mega_brain/test_painel.py` (lógica pura, sem depender dos
arquivos reais — esses são conferidos manualmente via bash, não em pytest).

### CORREÇÃO CRÍTICA — janela de descoberta (2026-07-25)

Achado: o scoring do Structured Prompting estava usando o **painel inteiro**
(2010-2026) pra decidir aceitar/rejeitar candidata, violando o protocolo do
projeto (seção 7 do `etapa_2.md`): só a janela de descoberta (jan/2019-
dez/2021) pode influenciar decisão de design; a de avaliação (jan/2022-
dez/2024) é só pra reportar resultado final, nunca pra decidir nada.

**Corrigido**: `mega_brain/painel.py` agora tem `JANELA_DESCOBERTA =
("2019-01-01", "2021-12-31")`, `JANELA_AVALIACAO = ("2022-01-01",
"2024-12-31")` e `filtrar_janela(serie, inicio, fim)`. O **painel usado pra
calcular a feature continua completo** (uma feature com `rolling(24)`
precisa de histórico antes de jan/2019) — só o *score* (IC/Sharpe) é
recortado pra janela de descoberta antes de decidir aceitar/rejeitar.
`runner.rodar_lote` já usa isso. As 33 candidatas do manifest foram
re-pontuadas com a janela certa (scores antigos descartados).

**Nota conceitual pro usuário** (caso pergunte de novo): essa restrição é só
do *processo de decisão da pesquisa* — uma vez que a Etapa 2/3 terminam e o
método é validado sem viés, o uso real do modelo usaria dado completo
(mesmo princípio do "walk-forward expansível" que a Etapa 3 já prevê).

**Bug relacionado, também corrigido**: `id` no manifest reiniciava do zero a
cada chamada de `runner.rodar_lote` (duplicava entre rodadas). Agora
`_proximo_id()` conta linhas existentes no manifest antes de numerar.

## Correção crítica na Etapa 1 (bancos excluídos)

Bug descoberto: bancos (ITUB4, BBDC4, BBAS3, SANB11, BPAC11) estavam
excluídos do universo desde o início — filtro de setor financeiro aplicado
na exportação do Economática (fora do código Python). Corrigido:
`acoes_completo.csv`/`composicao_ibov.csv` re-exportados, `ativos_ibov.csv`
regenerado (célula do `coleta_dados.ipynb`), `universo_ibovespa.csv`
regenerado (`uv run python -m data_extraction.build_universo` → **143
ativos**, era 134), Trends re-rodado (retomou pelo cache, só termos novos).

**Cuidado com `grep` em arquivo grande**: deu falso-negativo nesta sessão
pro `fundamentos.csv` (14MB) — usar Python (`Path.read_text` + `.count()`)
pra conferir presença de dado, não confiar cegamente em `grep` aqui.

## EM ANDAMENTO — Passo 6, DSPy/MIPRO (`mega_brain/dspy_pipeline.py`)

Design **combinado, ainda não implementado**:

```python
class GerarFeatureSignature(dspy.Signature):
    """<instrução geral -- MIPRO reescreve/otimiza isso ao longo das iterações>"""
    base_conhecimento: str = dspy.InputField(desc="schema+glossário+restrições, fixo")
    contexto_rodada: str = dspy.InputField(desc="candidatas já aceitas, evitar repetição")
    code: str = dspy.OutputField(desc="função compute_feature(panel) completa")
    justificativa: str = dspy.OutputField(desc="1-2 frases de racional econômico")

programa = dspy.ChainOfThought(GerarFeatureSignature)
```

- `base_conhecimento` é **input field**, não parte do docstring — MIPRO
  otimiza a instrução de "como pensar a tarefa", mas não deve reescrever/
  parafrasear regras técnicas (risco de erro).
- Métrica do MIPRO = reaproveita `validar_candidata` + `pontuar_candidata`
  (já com a janela de descoberta corrigida): falha validação → penalidade
  (-1); passa → `ic_medio + sharpe`. Mesmo shape de "IC+Sharpe+indicador de
  compila" que o `etapa_2.md` original já previa.
- Modelo: `claude-sonnet-5` (consistência com Structured Prompting).
  `dspy.LM("anthropic/claude-sonnet-5", api_key=...)` + `dspy.configure(lm=lm)`.
- `dspy.MIPROv2(metric=..., auto="light")` pra primeira rodada (custo).
- Trainset: `dspy.Example(base_conhecimento=..., contexto_rodada=...).with_inputs(...)` —
  não tem "label" tradicional (não é matching, é score econômico), então os
  exemplos só variam o `contexto_rodada` (podem reaproveitar as
  justificativas do manifest.jsonl como seed de diversidade).

**API do DSPy confirmada via WebFetch em 2026-07-25** (mudou desde
treinamento do modelo, não confiar em memória antiga): Signature de classe
com `InputField`/`OutputField`, `dspy.ChainOfThought(Signature)`,
`dspy.MIPROv2(metric=, auto="light"/"medium"/"heavy").compile(student,
trainset=[...])`. Dependência `dspy` **ainda não adicionada** ao projeto
(precisa `uv add dspy`).

**Explicação conceitual dada ao usuário** (caso precise repetir): Structured
Prompting = prompt fixo escrito à mão, só um humano melhora reescrevendo;
DSPy/MIPRO = busca automática de instrução, usando o score real (IC+Sharpe)
como função objetivo — analogia: Structured Prompting é ajustar
hiperparâmetro no olho, MIPRO é rodar uma busca bayesiana (tipo Optuna) onde
o "hiperparâmetro" é o texto da instrução.

**Próximo passo assim que retomar**: implementar `mega_brain/dspy_pipeline.py`
com o design acima, escrever testes (mockando a chamada do LM, mesmo padrão
de `test_structured_prompting.py`), rodar uma otimização pequena de verdade.

## Pendente (ordem original, seção 9 de `etapa_2.md`)

1. ~~Contrato~~ ✅
2. ~~Base de conhecimento~~ ✅
3. ~~Validação~~ ✅
4. ~~Scoring~~ ✅
5. ~~Structured Prompting~~ ✅ (laço fechado, 33 candidatas no pool)
6. DSPy/MIPRO — **em design, não implementado** (ver seção acima)
7. Rodar as duas rotas lado a lado, popular `candidates/` (Structured já
   popula; falta DSPy escrever no mesmo `manifest.jsonl` com `rota="dspy"`)
8. Consolidar as 4 configurações (Baseline/Structured/DSPy/Combined)

## Preferências de colaboração (ver memória do Claude também)

- pt-BR em conversa e código (docstrings/comentários/logs)
- Guiar, não executar — flexível: às vezes o usuário tenta sozinho primeiro,
  às vezes pede snippet/ajuda direta (esp. quando travado ou com prazo
  apertado). Testes: sempre o Claude escreve/roda. Boilerplate/ETL mecânico:
  Claude pode escrever direto, avisando.
- Sem `Co-Authored-By` nos commits
- Sempre verificar com dado real antes de afirmar que algo funciona (rodar
  de verdade, não só ler o código) — padrão seguido a sessão toda.
- Cuidado com `grep` em arquivo grande neste ambiente (ver acima) — preferir
  Python pra checagem de conteúdo.

## Git

Branch: `feature/data-extraction-adfs`. Tudo commitado até aqui (contrato,
KB, validação, scoring, structured prompting, painel real, runner, correção
da janela de descoberta). `dspy_pipeline.py` ainda não existe/commitado.
