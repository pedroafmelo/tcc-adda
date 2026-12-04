# Pool de features da LLM por tipo de dado

Gerado por `rodar.py`. Tipo = colunas do painel que o código da candidata usa.

## Pool das 120 candidatas aceitas (rodadas 1 e 2)

| Rota | só Trends | Trends + outra fonte | sem Trends | Total |
|---|---|---|---|---|
| Structured | 15 | 38 | 7 | 60 |
| DSPy | 5 | 40 | 15 | 60 |

## Top-10 aprovado na v6

| Rota | só Trends | Trends + outra fonte | sem Trends | Total |
|---|---|---|---|---|
| Structured | 1 | 7 | 2 | 10 |
| DSPy | 1 | 6 | 3 | 10 |

Candidatas do pool que usam cada família do Trends (uma candidata pode usar várias):

| Rota | ticker | empresa | setor | macro |
|---|---|---|---|---|
| Structured | 34 | 10 | 9 | 10 |
| DSPy | 13 | 10 | 12 | 17 |

Sem coluna detectada (conferir à mão): nenhuma.

## Exemplo: 1ª colocada do Top-10 de cada rota

### Structured (id 78, rodada 2)

IC médio na descoberta: +0.0527; Sharpe na descoberta (carteira dólar-neutra com peso = z-score da feature): +1.21. Colunas usadas: `preco`, `trends_macro_dolar`, `usd_brl_ptax` (Trends + outra fonte).

Justificativa gerada pela LLM: "Quando a atenção macro ao dólar (trends_macro_dolar) dispara acima do seu próprio histórico — um sinal de regime de aversão/volatilidade cambial, não de intenção de negociar de um ativo específico — espera-se que o reposicionamento de investidores seja diferenciado conforme a sensibilidade histórica de cada ação ao câmbio (beta cambial via correlação móvel entre retorno do ativo e variação da PTAX): exportadoras e empresas endividadas em dólar com alta correlação histórica devem reagir mais fortemente a esse pico de atenção do que ativos domésticos, capturando uma migração de atenção macro-wide em fluxo idiossincrático diferenciado por exposição cambial."

```python
def compute_feature(panel: pd.DataFrame) -> pd.Series:
    df = panel.copy()
    g = df.groupby('ativo')

    # retorno mensal do ativo e da ptax (variável de câmbio, broadcast)
    ret_ativo = g['preco'].pct_change()
    ret_ptax = g['usd_brl_ptax'].pct_change()

    tmp = pd.DataFrame({'ret_ativo': ret_ativo, 'ret_ptax': ret_ptax}, index=df.index)

    # sensibilidade histórica (beta) do ativo ao câmbio: correlação móvel de 12 meses
    fx_beta = tmp.groupby('ativo').apply(
        lambda x: x['ret_ativo'].rolling(12, min_periods=6).corr(x['ret_ptax'])
    )
    fx_beta.index = fx_beta.index.droplevel(0) if isinstance(fx_beta.index, pd.MultiIndex) and fx_beta.index.nlevels > 2 else fx_beta.index
    fx_beta = fx_beta.reindex(df.index)

    # surpresa de atenção macro ao dólar: z-score temporal (janela passada, sem centralização)
    dolar = df['trends_macro_dolar']
    dolar_g = dolar.groupby('ativo')
    dolar_mean = dolar_g.transform(lambda x: x.rolling(12, min_periods=6).mean().shift(1))
    dolar_std = dolar_g.transform(lambda x: x.rolling(12, min_periods=6).std().shift(1))
    dolar_z = (dolar - dolar_mean) / dolar_std.replace(0, np.nan)

    feature = fx_beta * dolar_z
    feature = feature.reindex(df.index)
    feature.name = None
    return feature
```

### DSPy (id 41, rodada 1)

IC médio na descoberta: +0.0543; Sharpe na descoberta (carteira dólar-neutra com peso = z-score da feature): +1.60. Colunas usadas: `margem_liquida`, `trends_macro_inflacao` (Trends + outra fonte).

Justificativa gerada pela LLM: "Um pico de atenção de busca por "inflação" acima do padrão histórico funciona como sinal de regime de ansiedade inflacionária do investidor de varejo; empresas com margem líquida elevada têm maior poder de repasse de custos (pricing power) e tendem a sofrer menos esse choque, enquanto empresas de margem baixa são penalizadas de forma desproporcional, antecipando diferenciação no retorno em excesso do mês seguinte dentro do mesmo regime macro."

```python
def compute_feature(panel: pd.DataFrame) -> pd.Series:
    def _zscore_temporal(x):
        # z-score temporal por ativo (nunca cross-sectional), janela fixa e positiva,
        # usa apenas dados até t (inclusive), sem look-ahead
        roll_mean = x.rolling(12, min_periods=12).mean()
        roll_std = x.rolling(12, min_periods=12).std()
        z = (x - roll_mean) / roll_std
        return z

    infl_attention = panel['trends_macro_inflacao']
    infl_zscore = (
        infl_attention
        .groupby(level='ativo', group_keys=False)
        .apply(_zscore_temporal)
    )

    margem = panel['margem_liquida']

    feature = infl_zscore * margem
    feature = feature.replace([np.inf, -np.inf], np.nan)
    feature = feature.reindex(panel.index)
    feature.name = 'inflacao_anxiety_x_margem_liquida'
    return feature
```
