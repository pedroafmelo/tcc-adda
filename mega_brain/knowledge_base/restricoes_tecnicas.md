# Restrições técnicas — ADFS Etapa 2

Regras inegociáveis para toda feature candidata. Vão pra todo prompt (Structured
Prompting e DSPy) e são checadas pelo pipeline de validação (`mega_brain/validation/`,
passo 3 — ainda não implementado neste ponto do projeto).

## Assinatura

Toda candidata é um módulo Python com exatamente uma função:

```python
def compute_feature(panel: pd.DataFrame) -> pd.Series:
    ...
```

`panel` tem `MultiIndex (ativo, data)` e as colunas descritas em `schema.md`. O
retorno deve ser o **sinal econômico bruto**, não normalizado (ver seção
"Normalização" abaixo) — o nome da função é fixo; não renomear.

## Sem look-ahead (point-in-time)

Toda feature em `(ativo, t)` só pode usar dado disponível até `t`. Na prática:

- Janelas de `rolling`/`ewm` sempre com tamanho **positivo e explícito** (ex.:
  `rolling(3)`, nunca `rolling(-3)` ou tamanho vindo de uma variável não
  documentada).
- Nunca usar `shift(-n)` (deslocamento negativo = olhar pro futuro).
- Nunca usar `rolling(..., center=True)` — centralizar a janela usa dados
  futuros dentro da própria janela.
- `groupby('ativo')` antes de qualquer operação de série temporal (rolling,
  ewm, shift) — sem isso, a janela mistura datas de ativos diferentes.

## Invariância à escala do Google Trends

O Google Trends divide cada termo pelo pico de buscas da janela da coleta (por
isso o valor vai de 0 a 100). Esse pico depende de dados futuros e muda a cada
coleta: o **nível** do Trends não tem significado próprio, só a variação no tempo
dentro do mesmo termo. Toda feature que usa colunas `trends_*` precisa dar o mesmo
resultado se o Trends de cada termo for multiplicado por uma constante positiva.

- Use transformações relativas da série do próprio termo: variação percentual
  (`pct_change`), log-diferença, razão contra a própria média móvel, z-score
  temporal do próprio ativo.
- Não use o nível cru, diferenças absolutas, nem somas, médias, razões ou
  produtos de níveis de termos diferentes (ticker, empresa, setor, macro): cada
  termo tem a sua própria constante desconhecida.
- Zeros: o Trends vale 0 quando o volume de busca é baixo — cerca de metade das
  linhas de `trends_ticker`, 17% de `trends_empresa` e 26% de `trends_setor`.
  Transformações relativas sobre zero dão NaN (0/0) ou infinito, e a candidata
  precisa de pelo menos 50% de valores válidos (ver "Cobertura cross-sectional
  mínima"). Trate os zeros de forma explícita: 0 → 0 é variação nula (preencha
  com 0), e "teve busca no mês" (Trends > 0) também é invariante à escala.
- Checado por `mega_brain.validation.checar_invariancia_escala`: a candidata é
  recalculada com cada termo multiplicado por constantes aleatórias em [0,5; 2] e
  rejeitada se a ordem entre ativos mudar (Spearman < 0,9999).

## Normalização cross-sectional

**Não é responsabilidade da candidata.** `compute_feature` devolve o sinal bruto;
`mega_brain.contract.normalizar_cross_sectional` aplica z-score por data depois,
sempre, pras duas rotas. Uma candidata que já normaliza por conta própria não é
mais correta — é redundante e potencialmente conflita com a normalização do
harness.

## Cobertura do índice de saída

O índice do retorno deve bater **exatamente** com `panel.index` — mesmo
`MultiIndex`, sem faltar nem sobrar linha. Onde não for possível calcular
(ex.: início da série, antes de a janela de rolling ter dados suficientes), o
valor correspondente deve ser `NaN`, nunca uma linha ausente. Checado por
`mega_brain.contract.validar_formato_saida`.

## Cobertura cross-sectional mínima

Uma candidata cuja saída é `NaN`/zero pra quase todos os ativos, na maior parte
das datas, é penalizada ou descartada — não aceita silenciosamente. (Limiar
exato e a lógica de contagem ficam no pipeline de validação, passo 3.)

## Redundância

Uma candidata muito correlacionada com uma feature já aceita no pool não agrega
valor e é descartada. (Métrica de correlação e limiar ficam no pipeline de
validação, passo 3.)

## Justificativa econômica

Sempre um campo separado do código (`justificativa`, nunca dentro do docstring
de `compute_feature`) — ver `mega_brain.contract.CandidateMetadata`. Deve
explicar, em 1–2 frases, por que a feature deveria ter poder preditivo, usando
o vocabulário de `glossario_economico.md` (ex.: "captura migração de atenção de
notícia pra intenção de negociar", não só "usa a coluna trends_ticker").

## Bibliotecas permitidas

`pandas`, `numpy`, `math`, `scipy` e `statsmodels` dentro de `compute_feature` —
sem I/O (arquivo, rede), sem `import` de nenhuma biblioteca (nem essas cinco: elas
já chegam prontas no namespace de execução, `import` dentro do código da
candidata é sempre proibido, use ou não use as libs liberadas).

Enforcement em `mega_brain/validation.py`: `checar_sem_lookahead_estatico` rejeita
qualquer `import`; `executar_candidata` só injeta essas cinco libs + um conjunto
restrito de builtins seguros no namespace do `exec()` — nada além disso está
acessível de dentro do código da candidata.
