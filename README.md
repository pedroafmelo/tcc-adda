# ADDA — Alternative Data Dynamic Allocation

Alocação dinâmica de carteiras no Ibovespa com **Black-Litterman**: as *views* vêm de modelos
de machine learning treinados sobre *features* de atenção do investidor (Google Trends) e de
fundamentos, geradas e selecionadas com LLMs; a aversão a risco e a confiança nas views são
moduladas pelo **regime de mercado** (Sparse Jump Model). Referências centrais: Da, Engelberg e Gao (2011);
Shu e Mulvey (2024); Black e Litterman (1992); Idzorek (2005).

O repositório entrega a configuração oficial **v7** (congelada: os modelos da v6 com a volatilidade
residual nas views, como em Grinold e Kahn) empacotada em artefatos, com
uma CLI que reproduz os resultados do artigo e gera a carteira de um mês com relatório em PDF.

## Instalação

Requer **Python 3.13** (as versões dos pacotes foram fixadas e testadas com ele). Duas rotas,
com as mesmas versões (`requirements.txt` é exportado do `uv.lock`):

**uv (recomendada)** — [uv](https://docs.astral.sh/uv/) instala o Python 3.13 se preciso:

```bash
git clone <url-do-repositorio> adda && cd adda
uv sync --frozen --python 3.13
uv run python -m adda backtest                 # reproduz o artigo (~1 min)
uv run python -m adda allocate --mes 2026-05   # carteira do mês + PDF
```

**pip com venv** — com um Python 3.13 já instalado:

```bash
git clone <url-do-repositorio> adda && cd adda
python3.13 -m venv .venv
source .venv/bin/activate                      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m adda backtest                        # reproduz o artigo (~1 min)
python -m adda allocate --mes 2026-05          # carteira do mês + PDF
```

Nessa rota, troque `uv run python` por `python` nos comandos abaixo. Os testes usam o `pytest`
(`pip install pytest`). Para regenerar o `requirements.txt` depois de mudar dependências:
`uv export --format requirements.txt --frozen --no-dev --no-emit-project -o requirements.txt`.

## Reproduzir o artigo

```bash
uv run python -m adda backtest          # ~1 min
uv run pytest -m reproducao             # confere contra os resultados oficiais da v7 (e os da v6)
```

O `backtest` usa só os artefatos e os dados incluídos (nenhuma chave). Ele escreve em
`saidas/v7/backtest/`:

- `comparacao_run_backtest.json` (views calibradas) e `comparacao_sem_views.json` (BL sem views,
  a referência): BL nas 4 configurações (Baseline, Structured, DSPy, Combined), com e sem regime,
  média-variância (mínimo risco, máximo retorno, máximo Sharpe), pesos iguais e Ibovespa, na
  janela de avaliação (jan/2022–mai/2026) e no subperíodo jan/2025–mai/2026;
- `tabelas/*.md|tex` (as `.tex` entram no artigo com `\input{}`), `figuras/*.pdf|png` e `pesos.csv`
  (o BL sem views aparece com o sufixo `_sem_views`, ex.: `combined_com_regime_sem_views`).

O teste compara cada número com `alocacao/resultados/versoes/v7_*/comparacao_run_backtest.json`
(tolerância 1e-9; na máquina de referência a maior diferença é 2e-15, do Random Forest).

## Carteira do mês

```bash
uv run python -m adda allocate --mes 2026-05
```

O mês é o **mês de decisão**: usa os dados até o fim de maio/2026 e a carteira vale para junho.
Saída em `saidas/v7/2026-05/`: `carteira.json` e `relatorio.pdf` (regime, carteira contra o
benchmark, mudanças contra o mês anterior, exposição setorial e avisos — δ de contingência,
ativos excluídos por liquidez ou histórico, ausência de views ou de regime). Por padrão usa a
configuração Combined com regime (`--configuracao` e `--sem-regime` mudam isso). Dentro da
janela de avaliação a carteira é idêntica à linha do backtest.

## Dashboard

```bash
uv run python -m adda dashboard     # http://127.0.0.1:8050 (~20 s para carregar painel e modelos)
```

- **Resultados:** tabela das estratégias (com e sem regime), retorno acumulado, drawdown, IC das
  previsões e ablações.
- **Carteira do mês:** a mesma carteira do `allocate` (regime, δ, pesos contra o Ibovespa,
  setores, mudanças, avisos) e o PDF para baixar.
- **Simulação:** refaz o Black-Litterman na janela de avaliação com outro fator de regime g, teto
  por ativo e custo, e compara com o resultado oficial (~5 s por simulação). τ não entra porque
  não altera os pesos.

Com `--config meu.yaml` o dashboard mostra a sua configuração (os resultados são calculados na
subida, ~1 min). Num servidor (ex.: Railway): `gunicorn adda.dashboard.wsgi:server --bind
0.0.0.0:$PORT --workers 1 --timeout 180` (prefixado com `uv run`), com o YAML em `ADDA_CONFIG`.
O dashboard não grava nada em disco. O `--timeout` é necessário: a carga leva de 20 s a ~1 min, e com o padrão de 30 s o
gunicorn mata o processo antes de ele subir. Carteiras e retornos derivam de dados licenciados da
Economatica, então o servidor exige senha: defina `ADDA_SENHA` (no Railway, em *Variables*) e
entre com o usuário `adda`. Sem a variável o processo nem sobe. No Railway o comando de início já
vem do `railway.json` (o gunicorn escuta na `PORT` que o Railway define). O `python -m adda dashboard` local
continua sem senha.

## Parâmetros

Tudo fica num YAML. O oficial é `config/v7.yaml` — **não edite**; copie e rode com
`--config meu.yaml`, mudando sempre `nome` (pasta `saidas/<nome>/`). Para testar só parâmetros
de alocação (g, teto, custo...) sem retreinar, mantenha `artefatos: v6` (os modelos oficiais):

```yaml
nome: sensibilidade_g3
artefatos: v6          # usa os modelos oficiais (artefatos/v6); sem esta linha, artefatos/<nome>
alocacao:
  g_regime: 3.0        # ... demais campos iguais aos do oficial
```

```bash
uv run python -m adda backtest --config sensibilidade_g3.yaml   # grava em saidas/sensibilidade_g3/
```

| Bloco | Conteúdo | Mudou? |
|---|---|---|
| `alocacao` | configuração do allocate, regime on/off, fator de regime g, τ, teto por ativo, custo por perna, volume mínimo, δ de contingência, histórico mínimo, volatilidade das views (`residual`; `total` só para reproduzir a v6) | refaz só o BL (segundos) |
| `treino` | janelas de descoberta, seleção e avaliação; início do holdout; fim do treino do SJM | `adda train` (e `adda regime`) |
| `dados` | snapshots usados (Economatica, Trends, macro, VIX, fatores, universo) | `adda train` e `adda regime` |
| `avaliacao` | estratégias, tabelas e figuras do backtest | — |

Valores sem sentido são recusados com mensagem (ex.: `alocacao.tau = -1: fora da faixa (0, 1]`):
τ ∈ (0, 1], g ∈ [1, 10], teto ∈ (0, 1], custo ∈ [0, 5%), δ > 0, histórico ≥ 12 meses, volume ≥ 0,
janelas em ordem e seleção/descoberta antes da avaliação. Os artefatos guardam com que `treino`
e `dados` (conteúdo dos arquivos, não só o nome) foram gerados; se o YAML não bater, a CLI manda
retreinar. Observação: com Ω = τ·diag(Σ), τ se cancela no posterior — mudar τ não muda os pesos.

## Meses futuros (ciclo de decisão)

```bash
cp .env.example .env                                   # chaves (ver abaixo)
uv run python -m adda update-data --fontes macro vix trends fatores economatica --economatica-csv <pasta>
# copie config/v7.yaml para meu.yaml, mude `nome`, tire `artefatos: v6`, aponte `dados` para os snapshots impressos
# e, se quiser avaliar os meses novos, estenda `treino.janela_avaliacao` até o último mês que
# já tem o retorno do mês seguinte completo (a CLI recusa se passar disso)
uv run python -m adda train --config meu.yaml
uv run python -m adda regime --config meu.yaml
uv run python -m adda allocate --config meu.yaml --mes 2026-12
```

O `update-data` grava arquivos novos e datados; nada do que o YAML oficial usa é sobrescrito.

O export da Economatica é **conferido** antes de entrar, contra o snapshot do YAML usado
(`--config`, padrão v7), no período em comum: mesmas colunas na mesma ordem, cobertura de ativos
e meses, retorno mensal de cada ativo (até 0,1 p.p.), volume (até 1%), Ibovespa (até 0,01 p.p.),
pesos no índice (até 0,01 p.p.) e fundamentos (até 1%); o último mês do snapshot antigo fica de
fora, porque pode ter sido exportado incompleto. Se não bater, a importação é recusada e nada fica
gravado; a mensagem diz o que divergiu, com exemplos. Se a diferença for legítima (dado revisado
pela Economatica), `--aceitar-divergencias` importa mesmo assim. O relatório fica em
`conferencia.md`, dentro da pasta do snapshot novo.
Depois da janela de avaliação a previsão de um mês só exige as features do mês; o modelo usado é
o do bloco anual (treinado com todos os meses até dezembro do ano anterior).

## Ciclo de pesquisa (offline)

Não faz parte da decisão mensal; a oficial (v7) usa as features já aprovadas na v6
(`artefatos/v6/features_aprovadas.json`).

```bash
uv run python -m adda features --config meu.yaml --confirmar   # LLM gera candidatas e refaz o Top-10 (pago)
uv run python -m adda select   --config meu.yaml               # escolhe modelo e hiperparâmetros (~25 min)
uv run python -m adda train    --config meu.yaml --sobrescrever
uv run python -m adda ablate trends_macro --sementes 100       # ablações (só a oficial; pesado)
```

## Dados

| Fonte | Incluído no repositório | Para atualizar |
|---|---|---|
| Economatica (preço, volume, composição do Ibovespa, fundamentos) | sim, `data/raw/economatica/` | export manual (`--economatica-csv`, conferido antes de entrar); Datafeed ainda não integrado |
| Google Trends | sim, snapshot congelado `trends_2026-11-21` | `SERPAPI_KEY` |
| BCB / IBGE (CDI, Selic, IPCA, IGP-M, PTAX, PIB) | sim | automático |
| VIX (yfinance) | sim | automático |
| Fatores próprios (metodologia NEFIN) | sim | automático ([endpoint público do Fatores Brasil](https://fatoresbrasil-production.up.railway.app/fatores/download)) |

Credenciais ficam só no `.env` (modelo em `.env.example`): `SERPAPI_KEY` e `ANTHROPIC_API_KEY`. Os dados ocupam ~14 MB e os artefatos ~12 MB (sem Git LFS).

## Estrutura

```
adda/            CLI (python -m adda), configuração/travas, artefatos, backtest, allocate, update-data, dashboard
config/v7.yaml   configuração oficial congelada (v6.yaml: a anterior, que gerou artefatos/v6)
artefatos/v6/    features aprovadas, modelos por bloco anual (ensemble de 10), SJM, manifesto
alocacao/        Black-Litterman, covariância, views calibradas, Markowitz, estratégias de comparação
modelagem/       modelos (RF, XGBoost, LSTM, GRU), walk-forward, seleção, persistência
mega_brain/      painel, geração e validação de features com LLM (ciclo de pesquisa)
regime/          Sparse Jump Model
relatorio/       tabelas, figuras e PDF mensal
data_extraction/ coleta de dados
analises/        análises e ablações do artigo (ablações em analises/ablacao/)
data/raw/        dados congelados
tests/           testes (`uv run pytest`; os lentos: `-m reproducao`)
```

## Limitações

- O Google normaliza o Trends pela janela inteira de cada coleta: uma coleta nova muda o
  histórico (por isso o oficial fica preso ao snapshot congelado e só entram features
  invariantes à escala).
- No backtest, ativo que sai da bolsa no mês seguinte não recebe view (herança da v6).
- A tolerância de 1e-9 vale na máquina de referência (macOS arm64); em outro sistema, BLAS e
  float32 da GRU podem mudar os últimos dígitos.
- Os artefatos usam `joblib`: dependem das versões travadas no `uv.lock` (registradas em
  `artefatos/v6/manifesto.json`).
- O Datafeed da Economatica ainda não está integrado ao `update-data`.
