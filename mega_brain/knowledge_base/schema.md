# Schema do painel — ADFS Etapa 2

Documenta o painel que `compute_feature(panel: pd.DataFrame) -> pd.Series` recebe
(contrato em `mega_brain/contract.py`) e de onde cada coluna vem. Painel mensal,
`MultiIndex (ativo, data)`, `ativo` = ticker sem sufixo de bolsa (ex.: `PETR4`).

## Universo de ativos

Fonte: `data_extraction/universo_ibovespa.csv` — colunas `ticker`, `empresa`,
`termo_setorial`. 134 tickers (união histórica de tudo que já esteve no Ibovespa;
~80 compõem o índice em um dado momento). É este arquivo que mapeia `ativo` ao nome
buscável (`empresa`) e ao termo setorial usado no Trends.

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
| `cdi` | diária | `cdi` | último valor observado no mês |
| `selic_diaria` | diária | `selic_diaria` | último valor observado no mês |
| `selic_meta` | diária (muda por decisão do Copom) | `selic_meta` | último valor observado no mês |
| `usd_brl_ptax` | diária | `usd_brl_ptax` | último valor observado no mês |
| `ipca` | já mensal | `ipca` | usar direto |
| `igpm` | já mensal | `igpm` | usar direto |

Regra de agregação (decisão de design, não ponto em aberto): séries diárias viram
mensais pegando o **último valor observado dentro do mês** (não a média) — é o
valor que estava em vigor no fechamento do mês, sem olhar pra frente. Todas as
colunas de macro são **broadcast**: mesmo valor pra todos os ativos naquele mês.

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

## Preço, volume e fundamentos (Economática) — pendente

**Ainda não existe no repo.** Vai ser extraído manualmente pelo usuário mais perto
da hora de usar (decisão do projeto — é backtest, não há pipeline de atualização
automática). Nomes de coluna exatos (`preco`, `volume`, indicadores fundamentalistas
específicos) ficam em aberto até o CSV real chegar; este documento será atualizado
nesse momento. Nenhuma feature de exemplo depende desses dados por enquanto.

## Resumo — colunas do painel v1 (sem Economática)

```
MultiIndex: (ativo, data)
trends_empresa, trends_ticker, trends_setor
trends_macro_selic, trends_macro_inflacao, trends_macro_dolar,
trends_macro_crise, trends_macro_recessao, trends_macro_juros
cdi, selic_diaria, selic_meta, usd_brl_ptax, ipca, igpm
vix
```
