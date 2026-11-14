# Schema do painel — ADFS Etapa 2

Documenta o painel que `compute_feature(panel: pd.DataFrame) -> pd.Series` recebe
(contrato em `mega_brain/contract.py`) e de onde cada coluna vem. Painel mensal,
`MultiIndex (ativo, data)`, `ativo` = ticker sem sufixo de bolsa (ex.: `PETR4`).

## Universo de ativos

Fonte: `data_extraction/universo_ibovespa.csv` — colunas `ticker`, `empresa`,
`termo_setorial`. 143 tickers (união histórica de tudo que já esteve no Ibovespa,
incluindo o setor financeiro — bancos foram excluídos por engano numa extração
inicial e corrigidos depois; ver `.claude/etapa_2_status.md`). É este arquivo que
mapeia `ativo` ao nome buscável (`empresa`) e ao termo setorial usado no Trends.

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
- **Fluxo** (volume, fluxo de capital — ver seções abaixo): soma do mês, não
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

## Fluxo de capital estrangeiro (B3)

Fonte bruta: `data/raw/preco_volume_fundamentos/fluxo_de_capital_estrageiro.xlsx`
(nome do arquivo tem esse typo mesmo, sem "n") — uma aba por ano (2015-2026),
cabeçalho mesclado no Excel. `mega_brain/painel.py` lê por posição: coluna 1 =
data, coluna 3 = fluxo líquido do dia (confirmado contra as colunas de
acumulado do mês/ano que também existem na planilha).

Coluna do painel: `fluxo_estrangeiro` = soma do fluxo diário no mês (é
variável de fluxo, mesma lógica do volume — nunca média nem último valor).
**Broadcast**: mesmo valor pra todos os ativos (é um agregado de mercado, não
por ativo). Só cobre 2015 em diante — painel começa em 2010, então os
primeiros ~5 anos ficam `NaN` nessa coluna.

## Resumo — colunas do painel (v2, com preço/fundamentos/fluxo)

```
MultiIndex: (ativo, data) — mensal, dia 1 do mês

trends_empresa, trends_ticker, trends_setor
trends_macro_selic, trends_macro_inflacao, trends_macro_dolar,
trends_macro_crise, trends_macro_recessao, trends_macro_juros
cdi, selic_diaria, selic_meta, usd_brl_ptax, ipca, igpm
vix
fluxo_estrangeiro
preco, volume_financeiro
valor_mercado, p_l, p_vpa, roe, margem_liquida,
divida_liquida_patrimonio, receita_liquida
```

Gerado por `mega_brain.painel.construir_painel()`. Testado com os dados reais
em 2026-07-25: 143 ativos × 198 meses (2010-01 a 2026-06) = 28.314 linhas.
