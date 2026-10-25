# Status da Etapa 2 (ADFS) — checkpoint 2026-07-26

> Documento de retomada. Se a conversa com o Claude for perdida (compactação,
> reinício, nova sessão), cole este arquivo inteiro como contexto — junto com
> `.claude/etapa_2.md` (o doc original da etapa) — pra continuar do mesmo ponto.

## ETAPA 2 COMPLETA (2026-07-26) — todos os 8 passos feitos, testados e commitados

Passo 8 (consolidação) fechado: `mega_brain/baseline.py` (5 features
manuais: Momentum, Value/earnings yield, Size, Qualidade/ROE, Atenção bruta
do Trends), `mega_brain/consolidacao.py` (Top-10 por rota + Baseline
inteiro + Combined = união dos Top-10) e
`mega_brain/candidates/consolidacao.md` (tabela com média/mediana +
discussão qualitativa dos temas econômicos por rota). 67 testes passando.
Manifest final: 33 structured + 22 dspy + 5 baseline = 60 candidatas.

**Próxima etapa do projeto**: Etapa 3 (Previsão de retornos cross-sectionais
— RF/XGBoost/LSTM/GRU), prompt já escrito em `.claude/etapa_3.md`. Ainda não
iniciada.

**Atualização 2026-07-26 (madrugada)**: o usuário pediu explicitamente pra eu
concluir o passo 6 sozinho (ia dormir, prazo apertado) -- decisão registrada
aqui pra não parecer que rodei uma otimização real de MIPRO sem autorização.
Passo 6 (DSPy/MIPRO) implementado, testado e **rodado de verdade** (chamadas
reais de API, não mock). Ver seção própria abaixo.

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

## Passo 6 — DSPy/MIPRO (`mega_brain/dspy_pipeline.py`) — COMPLETO E RODADO DE VERDADE

Implementado e commitado (commits `68f2d9f`, `a6c92cb`, `aa1be26`, `0ecb0f0`,
`336959f`). Rodei de ponta a ponta com dado e API reais (sem mock) — igual
ao padrão usado pro Structured Prompting.

**O que existe**:
- `GerarFeatureSignature` (`dspy.Signature`) — mesmo shape do design
  original (`base_conhecimento`/`contexto_rodada` como input fields,
  `code`/`justificativa` como output fields).
- `configurar_lm()` — `dspy.LM("anthropic/claude-sonnet-5", max_tokens=8192,
  cache=False)`.
- `construir_metrica(panel, retorno_futuro)` — reaproveita
  `validar_candidata` + `pontuar_candidata`, só na janela de descoberta;
  falha vira `-1.0`, sucesso vira `ic_medio + sharpe`.
- `montar_trainset(justificativas_aceitas)` — 4 exemplos variando só
  `contexto_rodada` (rodada vazia / 1/3 / 2/3 / todas as justificativas já
  aceitas), sem "label" tradicional.
- `otimizar_programa(...)` — `dspy.ChainOfThought` + `dspy.MIPROv2(auto="light")`.
- `salvar_programa`/`carregar_programa` — persistem o programa compilado em
  `mega_brain/candidates/dspy_programa_compilado/` (`save_program=True`,
  precisa `allow_pickle=True` pra carregar — artefato sempre gerado por nós
  mesmos). Existe porque `MIPROv2.compile` é caro (~10min de chamadas reais
  na rodada de 2026-07-26) — não faz sentido recompilar toda vez.
- `runner.py` ganhou `_rodar_lote_generico` (laço compartilhado pelas duas
  rotas) e `rodar_lote_dspy(n, programa, panel, retorno_futuro)`, que grava
  no mesmo `candidates/manifest.jsonl` com `rota="dspy"`.
- Testes: `tests/mega_brain/test_dspy_pipeline.py` (11 testes, todos com
  `dspy.utils.DummyLM` ou mock — nenhum teste automatizado chama a API real,
  mesmo padrão do Structured Prompting) + 2 novos em `test_runner.py`/
  `test_validation.py`. **55 testes passando no total**
  (`uv run pytest tests/mega_brain/ -v`).

**Bugs reais encontrados rodando de verdade** (só apareceram com dado e API
reais, nenhum teste mockado pegaria):
1. **`optuna` faltando**: `MIPROv2.compile` precisa de `optuna` (dependência
   opcional do DSPy) pra fase de busca — `ModuleNotFoundError` na primeira
   tentativa. Corrigido com `uv add optuna`.
2. **Truncamento por `max_tokens=4096`**: `ChainOfThought` soma um campo
   `reasoning` antes de `code`/`justificativa` — 4096 (mesmo valor do
   Structured Prompting) truncava respostas com frequência durante a
   otimização e causou 2 de 5 candidatas finais falharem (código cortado no
   meio, virou erro de pandas incompreensível: "Length of new_levels (3)
   must be <= self.nlevels (2)"). Subido pra `max_tokens=8192`.
3. **`SyntaxError` não tratada derrubava o lote inteiro**: sem
   `output_config.format=json_schema` (o DSPy não força isso como o
   Structured Prompting), o LLM às vezes devolve `code` cercado em
   ```` ```python ... ``` ```` (markdown). `checar_sem_lookahead_estatico`
   chamava `ast.parse(code)` sem `try/except` — uma `SyntaxError` crua
   propagava e matava o loop de `rodar_lote_dspy` inteiro, não só a
   candidata problemática. Corrigido em dois lugares: (a)
   `checar_sem_lookahead_estatico` agora converte `SyntaxError` em
   `ValueError` (rejeição normal, log e segue o lote); (b)
   `gerar_candidata_dspy` remove a cerca de markdown antes de devolver o
   `code`, pra não desperdiçar uma geração só por formatação.
4. **`dspy.LM` cacheia em disco por padrão**: como a primeira candidata de
   cada chamada de `rodar_lote_dspy` sempre parte do mesmo
   `contexto_rodada` vazio ("Nenhuma candidata aceita ainda nesta rodada."),
   duas chamadas em processos separados bateram no cache e geraram a
   **candidata idêntica** (`id=36` e `id=37` no manifest, scores idênticos
   até a última casa decimal). Corrigido com `cache=False` em
   `configurar_lm()`. **Nota**: os ids 36 e 37 ficaram no manifest como
   estão (registro real do que aconteceu, não apaguei) — são um duplicado
   conhecido, considerar isso ao consolidar no passo 8.

**Resultado real no manifest** (`mega_brain/candidates/manifest.jsonl`,
55 linhas, atualizado 2026-07-26): 33 `structured` + 22 `dspy` (pool
balanceado a pedido do usuário — rodou-se mais 15 lotes reaproveitando o
programa já compilado, 13 aceitas + depois 2 de backfill após liberar
`isinstance` na allowlist). Instrução final que o
MIPRO convergiu (de 3 propostas, venceu a de "comitê de risco" — framing de
consequência real de erro de look-ahead): salva em
`candidates/dspy_programa_compilado/` e reproduzida no histórico de commit
(`aa1be26`/`0ecb0f0`).

Design original (pra referência, já implementado conforme acima):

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

(Texto acima é o design original, anterior à implementação — mantido só
como referência histórica; ver a seção "Passo 6 — COMPLETO" logo acima pra o
que de fato existe hoje.)

## Próximo passo assim que retomar

Passo 8: **consolidar as 4 configurações** (Baseline/Structured/DSPy/Combined).
Isso ainda não foi discutido em detalhe com o usuário — é a próxima decisão
de design a alinhar junto com ele (ele quer participar dessa parte, não só
receber pronto, conforme `etapa_2.md` seção 8).

Antes disso, vale considerar (não decidido ainda):
- Rodar lotes maiores de DSPy pra ter um pool comparável em tamanho ao
  Structured (33 vs. 7 candidatas hoje é desbalanceado).
- Como tratar o duplicado conhecido (`id=36`/`id=37`) na hora de consolidar.
- Se cabe rodar `auto="medium"` numa segunda leva de MIPRO (custo maior,
  mas o "light" já mostrou o mecanismo funcionando de ponta a ponta).

## Pendente (ordem original, seção 9 de `etapa_2.md`)

1. ~~Contrato~~ ✅
2. ~~Base de conhecimento~~ ✅
3. ~~Validação~~ ✅
4. ~~Scoring~~ ✅
5. ~~Structured Prompting~~ ✅ (laço fechado, 33 candidatas no pool)
6. ~~DSPy/MIPRO~~ ✅ (implementado, testado, rodado de verdade — 7 candidatas)
7. ~~Rodar as duas rotas lado a lado, popular `candidates/`~~ ✅ (mesmo
   manifest.jsonl, 33 structured + 7 dspy — ver observação acima sobre
   balancear o tamanho dos pools antes de consolidar)
8. Consolidar as 4 configurações (Baseline/Structured/DSPy/Combined) —
   **próximo passo**, ainda não iniciado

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
