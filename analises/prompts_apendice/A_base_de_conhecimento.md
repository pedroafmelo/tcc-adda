# Base de conhecimento enviada à LLM (schema + glossário + restrições técnicas)

Igual nas duas rotas: no Structured Prompting compõe o prompt de sistema; na DSPy entra como campo de entrada.

---

# Schema do painel — ADFS Etapa 2

Documenta o painel que `compute_feature(panel: pd.DataFrame) -> pd.Series` recebe
(contrato em `mega_brain/contract.py`) e de onde cada coluna vem. Painel mensal,
`MultiIndex (ativo, data)`, `ativo` = ticker sem sufixo de bolsa (ex.: `PETR4`).

## Universo de ativos

Fonte: `data_extraction/universo_ibovespa.csv` — colunas `ticker`, `empresa`,
`termo_setorial`. 168 tickers: todo ativo com peso no Ibovespa em algum mês desde
2010-01 (inclui quem saiu do índice cedo). É este arquivo que mapeia `ativo` ao nome
buscável (`empresa`) e ao termo setorial usado no Trends.

O painel tem linhas para todos os tickers em todos os meses, mas **a feature só é
avaliada nos membros do índice em cada mês** (composição ponto-no-tempo): o z-score
mensal usa média/desvio dos membros, e o IC/Sharpe usa só eles. O alvo é o retorno do
mês seguinte em excesso ao Ibovespa.

## Atenção (Google Trends)

Fonte bruta: `data/raw/trends/trends_*.parquet`, formato long:

| coluna | tipo | descrição |
|---|---|---|
| `termo` | str | termo de busca literal (ex.: `"Petrobras"`, `"PETR4"`, `"petróleo"`, `"Selic"`) |
| `categoria` | str | uma de `empresa`, `ticker`, `setor`, `macro` |
| `ticker_ativo` | str ou `NaN` | ativo associado ao termo; `NaN` quando `categoria == "macro"` (termo não é de um ativo específico) |
| `data` | datetime | mês (dia 1) |
| `valor` | int 0–100 | intensidade de busca relativa (escala do Trends, não comparável entre termos diferentes) |

Colunas do painel derivadas (um pivot de `termo`/`categoria` para `ativo`):

- `trends_empresa`, `trends_ticker`, `trends_setor` — valor do Trends para o termo
  daquela categoria associado ao `ativo` da linha (via `ticker_ativo`, ou via
  `termo_setorial` do universo no caso de `setor`, já que vários ativos
  compartilham o mesmo termo setorial).
- `trends_macro_<termo>` — um por termo de `TERMOS_MACRO` (hoje: `selic`,
  `inflacao`, `dolar`, `crise`, `recessao`, `juros`; ver `data_extraction/config.py`).
  **Broadcast**: mesmo valor repetido para todos os ativos naquele mês, já que
  esses termos não são específicos de nenhum ativo.

## Macro (BCB SGS / SIDRA)

Fonte bruta: `data/raw/macro/*.parquet`, formato long (`serie`, `data`, `valor`),
exceto os dois arquivos `sidra_*` (formato wide bruto da API do IBGE, ainda não
limpo — ver nota abaixo).

| série | frequência bruta | coluna no painel | agregação mensal |
|---|---|---|---|
| `cdi` | diária, **taxa** (% ao dia) | `cdi` | **acumulada/composta no mês**: `prod(1 + valor/100) - 1` |
| `selic_diaria` | diária, **taxa** (% ao dia) | `selic_diaria` | acumulada/composta no mês (mesma regra do CDI) |
| `selic_meta` | diária (muda por decisão do Copom), **nível** (% a.a.) | `selic_meta` | último valor observado no mês |
| `usd_brl_ptax` | diária, **nível** (câmbio) | `usd_brl_ptax` | último valor observado no mês |
| `ipca` | já mensal | `ipca` | usar direto |
| `igpm` | já mensal | `igpm` | usar direto |

Regra de agregação (decisão de design, não ponto em aberto) — **depende da
natureza da variável**, não é uma regra única pra tudo:
- **Taxa diária** (`cdi`, `selic_diaria`): não é média nem último valor — é
  **composição de juros** (`prod(1 + v/100) - 1`). Ex.: 3 dias de 1% ao dia
  viram 3,03% no mês, não 3% (soma) nem 1% (último dia).
- **Nível/preço** (`selic_meta`, `usd_brl_ptax`, `vix`): último valor
  observado no mês — é a "foto" do nível vigente no fechamento, sem olhar
  pra frente.
- **Fluxo** (volume — ver seções abaixo): soma do mês, não
  média nem último valor — é o total acumulado, não uma foto de um instante.

Todas as colunas de macro são **broadcast**: mesmo valor pra todos os ativos
naquele mês.

**Nota — SIDRA (PIB, IPCA detalhado)**: `sidra_pib_2026-07-07.parquet` e
`sidra_ipca_detalhado_2026-07-07.parquet` vêm em formato wide bruto da API
(colunas `NC`, `NN`, `MC`, `D1C`... com nomes de campo do IBGE, não nomes de
série legíveis) e precisam de um passo de limpeza antes de virar coluna do
painel — não estão prontos pra uso direto. Ficam de fora do painel v1; entram
depois se alguma feature precisar especificamente de PIB.

## VIX

Fonte bruta: `data/raw/vix/vix_*.parquet` — diário, colunas `data`, `open`,
`high`, `low`, `close`. Coluna do painel: `vix` = `close` do último dia útil do
mês (mesma regra de "último valor observado", broadcast pra todos os ativos).

## Preço e volume (Economática)

Fonte bruta: `data/raw/preco_volume_fundamentos/preco_volume.csv`, já mensal
(formato `"Jan-2008"`), `encoding="latin1"`. Colunas do painel:

- `preco` — fechamento **ajustado** por proventos/desdobramentos (nunca usar
  preço não ajustado — desdobramento vira retorno falso).
- `volume_financeiro` — volume negociado no mês, **em milhares de R$**
  (herdado sem conversão da coluna bruta `Volume$|Em moeda orig|em milhares`
  — confirmado batendo o valor de PETR4 contra a ordem de grandeza real de
  liquidez da ação; ex.: 26.459.939 no painel = R$ 26,46 bilhões, não
  R$ 26,46 milhões).

## Fundamentos (Economática)

Fonte bruta: `data/raw/preco_volume_fundamentos/fundamentos.csv`, trimestral,
`encoding="latin1"`. Os nomes de coluna do CSV vêm com encoding quebrado e
cabeçalho mesclado — `mega_brain/painel.py` lê por **posição**, não por nome.

Point-in-time via `merge_asof`: cada trimestre só entra no painel a partir do
mês em que foi **divulgado** (coluna `DtDvlg(DesApr)`, lag mediano de 44 dias
vs. fim do trimestre — bate com o prazo real de ITR). Quando essa coluna vem
vazia ou com lag > 200 dias (tem pelo menos um outlier de ~3000 dias na
planilha — erro de digitação na fonte), cai no fallback `Data do Bal + 90 dias`.

Colunas do painel: `valor_mercado`, `p_l`, `p_vpa`, `roe`, `margem_liquida`,
`divida_liquida_patrimonio`, `receita_liquida`.

**Unidade de `divida_liquida_patrimonio`**: confirmado na plataforma do
Economática — vem em **%**, não como razão pura (72,6 significa 72,6% do
patrimônio, não "72,6 vezes"). Valores além de **±500%** viram `NaN` na
construção do painel (`mega_brain/painel.py`) — acontece quando o patrimônio
líquido da empresa está perto de zero (ex.: empresa em recuperação judicial),
o que faz a razão explodir matematicamente (base tinha de -24436% a +17910%).
Sem esse corte, um único valor desses contaminaria o z-score cross-sectional
do mês inteiro em `normalizar_cross_sectional` — não é só a linha da empresa
que fica ruim, é todo mundo naquele mês.

**Bancos**: `divida_liquida_patrimonio` não é comparável entre banco e
não-banco (depósito não é "dívida" no mesmo sentido de alavancagem de risco).
Não filtrado automaticamente ainda — se uma feature for usar essa coluna,
considerar excluir ou tratar separadamente o setor financeiro
(`termo_setorial == "intermediários financeiros"`).

## Resumo — colunas do painel (v3, com preço/fundamentos)

```
MultiIndex: (ativo, data) — mensal, dia 1 do mês

trends_empresa, trends_ticker, trends_setor
trends_macro_selic, trends_macro_inflacao, trends_macro_dolar,
trends_macro_crise, trends_macro_recessao, trends_macro_juros
cdi, selic_diaria, selic_meta, usd_brl_ptax, ipca, igpm
vix
preco, volume_financeiro
valor_mercado, p_l, p_vpa, roe, margem_liquida,
divida_liquida_patrimonio, receita_liquida
```

Gerado por `mega_brain.painel.construir_painel()`: 168 ativos × 198 meses
(2010-01 a 2026-06) = 33.264 linhas.


---

# Glossário econômico — categorias de atenção (ADFS Etapa 2)

Cada categoria de termo de busca do Google Trends tem uma leitura econômica
diferente. Isso importa porque a LLM que gera features precisa saber **por que**
uma categoria seria preditiva, não só que a coluna existe — a justificativa
econômica exigida de cada candidata depende disso.

Base conceitual: atenção de busca como proxy de atenção do investidor de varejo
(linha de pesquisa que segue Da, Engelberg & Gao, "In Search of Attention", 2011 —
volume de busca antecipa comportamento de negociação e retorno de curto prazo,
sobretudo entre investidores menos sofisticados).

## `trends_empresa` — nome da empresa (ex.: "Petrobras")

Busca mais ampla, não necessariamente de quem já é investidor. Captura atenção
gerada por **notícia/evento** (resultado trimestral, escândalo, produto novo,
mudança de CEO) — inclui gente só se informando, não necessariamente decidindo
comprar ou vender. Sinal mais "ruidoso": alta correlação com cobertura de mídia,
correlação mais fraca com intenção de negociar.

## `trends_ticker` — código de negociação (ex.: "PETR4")

Quem busca o ticker literal, em vez do nome da empresa, tipicamente já sabe que é
uma ação e está checando cotação, olhando o home broker, ou pesquisando antes de
uma ordem. É o sinal mais próximo de **intenção de negociação de varejo** entre
as três categorias específicas de ativo — o candidato mais direto pra hipótese
central do projeto (atenção antecipando deslocamento de fluxo).

## `trends_setor` — termo setorial (ex.: "petróleo", "banco")

Não é específico de uma empresa — um pico em "petróleo" pode ser sobre o preço
do barril, geopolítica, ou qualquer empresa do setor, não necessariamente sobre
um ativo em particular. Efeito esperado: **contágio dentro do setor** — atenção
setorial alta pode antecipar movimento correlacionado em todas as ações daquele
subsetor, não um sinal idiossincrático de uma ação específica. Uma feature bem
desenhada aqui provavelmente combina isso com algo que diferencie os ativos
*dentro* do setor (ex.: rank de correlação de retorno com o setor).

## `trends_macro_*` — termos macroeconômicos (Selic, inflação, dólar, crise, recessão, juros)

Não é sobre nenhum ativo — é sobre o **estado geral do humor do investidor de
varejo em relação ao mercado**. Picos costumam vir junto de aversão a risco
("crise", "recessão") ou de decisões de política monetária ("Selic", "juros").
Duas leituras possíveis, e a candidata deveria deixar explícito qual está usando:

1. **Variável de controle**: separar atenção idiossincrática de um ativo/setor de
   atenção que é só reflexo do humor geral do mercado (evita que a feature de
   ticker/setor esteja, na prática, só recapturando um efeito macro-wide).
2. **Sinal de regime**: nível ou variação desses termos como proxy de aversão a
   risco — relevante inclusive pra Etapa 4 (identificação de regime via SJM), não
   só pra geração de features de retorno cross-sectional aqui.

## Interação entre categorias

A comparação entre categorias é, em si, informativa: por exemplo,
`trends_ticker` subindo mais rápido que `trends_empresa` no mesmo mês sugere que
o aumento de atenção está migrando de "notícia" pra "intenção de negociar" — um
padrão que nenhuma das duas colunas sozinha capturaria.


---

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
