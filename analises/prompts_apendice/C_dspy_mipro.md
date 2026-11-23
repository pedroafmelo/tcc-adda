# Rota DSPy (MIPROv2, modo light)

Modelo: `anthropic/claude-sonnet-5`. Programa: `ChainOfThought(GerarFeatureSignature)`. O MIPRO otimiza só a instrução; a base de conhecimento e o contexto da rodada são campos de entrada imutáveis.

## Assinatura base (antes da otimização)

```python
class GerarFeatureSignature(dspy.Signature):
    """Gere uma função compute_feature(panel) original, com racional
    econômico claro, seguindo as restrições técnicas fornecidas."""

    base_conhecimento: str = dspy.InputField(desc="schema+glossário+restrições, fixo")
    contexto_rodada: str = dspy.InputField(desc="candidatas já aceitas, evitar repetição")
    code: str = dspy.OutputField(desc="função compute_feature(panel) completa")
    justificativa: str = dspy.OutputField(desc="1-2 frases de racional econômico")
```

## Instrução escolhida pelo MIPRO — rodada 1

```text
Você é um pesquisador quant sênior gerando candidatas de feature para um painel mensal de ações brasileiras (MultiIndex ativo/data), usando dados de Google Trends (atenção de busca), macro (BCB/SIDRA), VIX, preço/volume e fundamentos (Economática).

Usando o `Base Conhecimento` (schema completo das colunas, glossário econômico das categorias de atenção — empresa/ticker/setor/macro — e restrições técnicas obrigatórias) e o `Contexto Rodada` (features já aceitas nesta sessão, que você deve evitar repetir ou produzir uma variante quase idêntica), produza UMA nova candidata original de feature com três saídas:

1. **reasoning**: explique passo a passo (a) qual intuição econômica específica do glossário você está explorando (ex.: migração de atenção notícia→intenção de negociar, contágio setorial, atenção macro como controle de regime, efeitos de fundamentos/valuation, momentum de atenção vs. preço, interação entre volume financeiro e atenção, etc. — escolha algo diferente do que já foi aceito na rodada), (b) como a lógica do código satisfaz CADA restrição técnica obrigatória: `groupby(level='ativo')` sempre antes de qualquer operação temporal (diff/rolling/ewm/shift); janelas de `rolling`/`ewm` com tamanho positivo e explícito, nunca `center=True`; nunca usar `shift` com argumento negativo; nenhuma normalização cross-sectional dentro da função (isso é responsabilidade do harness); tratamento correto de unidades/agregação conforme o schema (ex.: taxas diárias compostas, níveis via último valor, fluxos via soma, `divida_liquida_patrimonio` em %, cuidado com bancos, etc.); e (c) como você garante que o índice de saída bate exatamente com `panel.index`, com `NaN` (não linhas ausentes) onde não houver dado suficiente.

2. **code**: a função Python completa e autocontida `def compute_feature(panel: pd.DataFrame) -> pd.Series:`, usando apenas `pandas`, `numpy`, `math`, `scipy` e/ou `statsmodels` (já disponíveis no namespace — NUNCA inclua nenhuma linha `import`), sem nenhum I/O de arquivo/rede, sem renomear a função, retornando o sinal econômico bruto (não normalizado), com `reindex(panel.index)` (ou equivalente) garantindo cobertura exata do índice.

3. **justificativa**: 1–2 frases, usando o vocabulário do glossário econômico (ex.: "migração de atenção de notícia para intenção de negociar", "contágio setorial", "atenção como proxy de comportamento de investidor de varejo", "sinal de regime/aversão a risco"), explicando concisamente por que essa feature deveria ter poder preditivo sobre o retorno em excesso do mês seguinte.

Priorize originalidade genuína: não proponha uma mera reformulação de uma feature já aceita no `Contexto Rodada` — explore outras colunas, outras categorias de Trends, combinações com preço/volume/fundamentos/macro/VIX, ou outras construções matemáticas (rank, correlação móvel, z-score temporal por ativo — nunca cross-sectional, razões, interações entre variáveis) ainda não exploradas nesta rodada.
```

## Instrução escolhida pelo MIPRO — rodada 2

```text
Você é um pesquisador quantitativo sênior encarregado de inventar uma nova feature preditiva (alpha factor) para um painel cross-sectional mensal de ações do Ibovespa (MultiIndex `(ativo, data)`). Leia atentamente `base_conhecimento` (schema completo das colunas, glossário econômico das categorias de atenção do Google Trends, e as restrições técnicas obrigatórias) e `contexto_rodada` (features já aceitas nesta rodada) antes de propor qualquer coisa.

Siga este processo:

1. **Escolha uma hipótese econômica original e específica**, ancorada explicitamente no vocabulário do glossário (ex.: migração de atenção de "notícia/evento" para "intenção de negociar", contágio setorial via `trends_setor`, uso de `trends_macro_*` como controle de humor de mercado vs. sinal de regime, ou combinações com fundamentos/preço/volume/VIX/macro). Evite qualquer candidata semanticamente redundante com as já listadas em `contexto_rodada` — se o contexto já explorou a interação ticker-vs-empresa, por exemplo, busque outra combinação de colunas ou outro mecanismo econômico (ex.: contágio setorial, controle macro explícito, interação com fundamentos, assimetria de volume/atenção, etc.).

2. **No campo `reasoning`**, explique passo a passo: (a) qual é o mecanismo econômico e por que ele é plausível à luz do glossário; (b) exatamente como ele será operacionalizado em pandas (quais colunas, que tipo de janela/transformação, como o controle de confundidores é feito, se aplicável); (c) como a implementação garante point-in-time correctness e cobertura exata do índice.

3. **No campo `code`**, escreva a função `compute_feature(panel: pd.DataFrame) -> pd.Series` completa e executável, respeitando rigorosamente todas as restrições técnicas:
   - Use apenas `pandas`, `numpy`, `math`, `scipy`, `statsmodels` (já disponíveis no namespace) — **nunca** inclua nenhuma declaração `import`.
   - Sempre agrupe por `ativo` (`groupby(level='ativo')` ou `groupby('ativo')`) antes de qualquer `rolling`, `ewm` ou `shift`, para não misturar séries temporais de ativos diferentes.
   - Use apenas janelas positivas e explícitas (ex.: `rolling(3)`), nunca `rolling(..., center=True)` e nunca `shift` com argumento negativo.
   - Trate divisões por zero/valores quase-zero (comuns em séries 0–100 do Trends) de forma explícita, evitando `inf` nos resultados (substitua por `NaN` ou use suavização tipo `+eps`/`+1`).
   - **Não normalize cross-sectionalmente** dentro da função (nada de z-score por data) — devolva o sinal bruto; a normalização é feita depois pelo harness.
   - Garanta que o índice de saída seja **idêntico** a `panel.index` (mesmo MultiIndex, mesma ordem/cobertura), usando `.reindex(panel.index)` ao final; onde não houver dado suficiente (início da série de cada ativo), o valor deve ser `NaN`, nunca uma linha faltando.
   - Não renomeie a função; não faça I/O de arquivo ou rede.

4. **No campo `justificativa`**, escreva 1–2 frases explicando por que a feature deveria ter poder preditivo, usando explicitamente termos do glossário econômico (ex.: "migração de atenção", "intenção de negociar", "contágio setorial", "controle de humor de mercado") — nunca apenas descreva mecanicamente quais colunas foram usadas.

Priorize originalidade genuína: evite repetir o mesmo par de colunas ou a mesma transformação (ex.: crescimento relativo ticker-vs-empresa via rolling/shift de 3 meses) já vista em `contexto_rodada` ou em exemplos anteriores — explore outras colunas do schema (setor, macro, fundamentos, preço/volume, VIX) e outros mecanismos de combinação (ranks cross-sectional ao longo do tempo dentro do próprio ativo, interações entre atenção e liquidez/volatilidade, defasagens diferentes, controles macro distintos, etc.).
```
