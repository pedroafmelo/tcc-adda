# Mapeamento de Fontes de Dados para a Estratégia ADFS — Mercado Brasileiro (B3/Ibovespa)

## TL;DR
- Para um projeto de desafio com orçamento baixo, é totalmente viável montar a estratégia ADFS quase 100% com fontes gratuitas em Python: preço/volume via **rb3/COTAHIST + yfinance + brapi.dev**, macro via **python-bcb (SGS/PTAX) + sidrapy + ipeadatapy**, atenção via **pytrends**, sentimento via **GDELT (gratuito, suporta português) + scraping/RSS + LLM**, e os enriquecedores brasileiros (fluxo estrangeiro da B3 e fundamentos da CVM) também são gratuitos.
- A categoria mais cara/trabalhosa é a de **opções** (adaptação do SpiderRock): superfície de IV/skew/gregas históricas só existe de forma robusta via OPLAB (pago — ECO R$180/ano, BIZ R$450/ano, com API só no plano PRO e uso exclusivamente pessoal) ou via cálculo próprio em cima do COTAHIST com a rb3 — recomendo incluí-la apenas para PETR4/VALE3/índice ou tratá-la como extensão opcional.
- A maior lacuna estrutural é **consenso de analistas (equivalente TrueBeats/IBES)**: o padrão profissional (LSEG I/B/E/S, Bloomberg) é caro e B2B; para o desafio, use **Investing.com (gratuito)** ou o **Módulo Forecast do StatusInvest (R$11,90/mês "Apenas Brasil"; R$20,10/mês Brasil+EUA)** como proxy de preço-alvo/recomendação.

## Key Findings

A estratégia ADFS combina três artigos de referência americanos. Mapeando cada dataset original para o Brasil:

1. **Preço/volume (universo EDI, 2.500+ ações)** — no paper de LLM, "the price-volume universe covers standard market data for over 2,500 securities" → no Brasil, o COTAHIST da B3 cobre todo o universo listado desde 1986, acessível via rb3, yfinance (.SA), brapi.dev e MetaTrader5. Gratuito e maduro.
2. **TrueBeats (ExtractAlpha — estimativas sell-side, surpresas de EPS/receita)** — construído de forma estritamente point-in-time e sobreposto ao universo EDI → no Brasil não há equivalente gratuito robusto. Proxies: consenso/preço-alvo gratuito (Investing.com), StatusInvest Forecast (barato), ou pago institucional (LSEG I/B/E/S, Bloomberg, Economática, Comdinheiro). Os fundamentos brutos para construir surpresas/revisões estão na CVM (DFP/ITR) gratuitamente.
3. **SpiderRock Option Features (IV, skew, term structure, order flow, put/call, gamma)** → o COTAHIST inclui opções (prêmios) e a rb3 calcula IV/gregas; OPLAB e opcoes.net.br oferecem IV histórica pronta. A liquidez concentrada limita severamente a aplicabilidade cross-sectional.
4. **Google Trends (Pai 2018)** → pytrends (mesma fonte); X/Twitter agora é pago/inviável a baixo custo.
5. **Black-Litterman + Sparse Jump Model (Shu & Mulvey)** → consome os outputs acima + macro (BCB/IBGE) e fluxo da B3; não exige fonte de dados nova além das demais.

O artigo de geração de features via LLM identificado é **"Generative AI for Stock Selection"**, de **autor único Keywan Christian Rasekhschaffe** (Product Manager na Code Willing, ex-Diretor de Pesquisa Quantitativa na Quantbot Technologies), submetido ao arXiv (2602.00196) em **30 de janeiro de 2026**. Ele usa exatamente os três datasets (Price Universe, TrueBeats da ExtractAlpha, SpiderRock), com três configurações — baseline, RAG estruturado e DSPy/MIPRO programático — sobre dados de **2015–2024** (incluindo o choque de volatilidade da COVID e o ciclo de alta de juros de 2022), com avaliação de **retornos diários de janeiro/2019 a dezembro/2024**. O paper reporta "Sharpe improvements ranging from 14% to 91% depending on dataset and configuration", ICs na faixa de 0,003–0,010 e correlação baixa com fatores tradicionais (0,066–0,147) — ou seja, o ganho vem de features novas, não de redundância com fatores conhecidos. Isso reforça a tese central da ADFS: gerar features de "atenção" por LLM que sejam ortogonais aos fatores clássicos.

---

## Details

### Categoria 1 — Preço e volume históricos de ações brasileiras

| Fonte | Tipo de acesso | Custo | Cobertura histórica | Como obter |
|---|---|---|---|---|
| **B3 COTAHIST (oficial)** | Download manual (.zip/.txt) ou via libs | Gratuito | Diário desde 1986 (recomendado ≥1995, pós-estabilização monetária) | Site B3 "Cotações históricas"; parsing por layout fixo. Bibliotecas: `rb3` (R), `b3`/pybov (Python). **Não ajustado** por proventos/desdobramentos |
| **rb3 (R) / COTAHIST** | Biblioteca (webscraping + parser) | Gratuito | Diário/mensal/anual desde 1986 | `fetch_marketdata("b3-cotahist-yearly", year=2000:2025)`; `cotahist_equity_options_superset()` para opções. Melhor opção para séries longas reprodutíveis |
| **yfinance** | Biblioteca Python | Gratuito | Diário desde ~2000 (varia por ticker) | `yf.Ticker("PETR4.SA").history(period="max")`; índice Ibovespa `^BVSP`. Atraso 15min; bloqueio temporário se muitas requisições; qualidade variável em small caps; já ajustado |
| **brapi.dev** | API REST + SDK Python (`pip install brapi`) | Freemium (4 ações de teste sem token: PETR4/VALE3/ITUB4/MGLU3; plano pago para 10+ anos e universo completo) | 10+ anos no plano superior; ~1 ano nos intermediários | `GET /api/quote/{ticker}?range=10y&interval=1d`. Fontes: B3 (preços), CVM, BCB |
| **MetaTrader5** | Biblioteca Python (`pip install MetaTrader5`) | Gratuito (requer conta em corretora + terminal Windows) | Tipicamente ~5 anos (limite do datafeed da corretora) diário/intraday/tick | `mt5.copy_rates_range(...)`. Só Windows; histórico curto é a maior limitação para backtest longo |
| **Alpha Vantage** | API REST | Freemium (25 req/dia grátis; pago US$49,99–249,99/mês) | 20+ anos diário | Cobertura BR fraca/inconsistente (sufixo .SAO); melhor para US. Não recomendado como fonte primária BR |
| **dadosdemercado.com.br** | API REST | Freemium (token; limites ajustáveis sob contato) | Cotações + fluxo desde 2010 | `GET /v1/tickers/{ticker}/quotes`. Agrega cotações, fundamentos, fluxo estrangeiro |
| **Status Invest / Investing.com** | Scraping web | Gratuito (scraping) | Vários anos | Sem API oficial; scraping frágil. Útil como fonte secundária/validação |
| **Economática** | Terminal/Excel/API/DataFeed | Pago (B2B, "caro", sob cotação) | Desde 1986, +5 mil empresas, +25 mil fundos | Padrão institucional; usuário já conhece |

**Recomendação:** usar **rb3 (COTAHIST)** como base canônica para o universo completo e séries longas (ajustando proventos manualmente), com **yfinance** para conveniência/validação e **brapi.dev** para preços já ajustados via API limpa.

---

### Categoria 2 — Opções sobre ações/índices brasileiros (adaptação do SpiderRock)

| Fonte | Tipo de acesso | Custo | Cobertura histórica | Como obter |
|---|---|---|---|---|
| **B3 COTAHIST + rb3** | Biblioteca (cálculo próprio de IV/gregas) | Gratuito | Diário desde 1986 (prêmios de opções) | `cotahist_options_by_symbol_superset("PETR4", ch, yc)` + pacote `oplib`/Black-Scholes; combina com curva de juros (`yc_get`) para IV e delta |
| **OPLAB** | Plataforma + API (token) | Pago: ECO **R$180/ano**, BIZ **R$450/ano**, TOP ~R$999/ano, PRO ~R$1.500/ano; 30 dias grátis | Séries históricas de IV e gregas (delta/gama/vega/theta/rho) | API **disponível exclusivamente no plano PRO**, **uso exclusivamente pessoal/não-comercial**, limites de **50 requisições/segundo** e **100 requisições/minuto**. Histórico via API gated por plano |
| **opcoes.net.br** | Web (sem API) | Freemium (Standard/Premium pagos) | Histórico de IV por call/put e por faixa ATM/ITM/OTM com percentil | Scraping; bom para IV histórica pronta, mas sem API programática |
| **Comdinheiro (Nelogica)** | Plataforma + API | Pago B2B (sob cotação) | Ampla | API disponível; foco fundamentalista/carteiras |
| **Profit/Nelogica, Cedro, corretoras** | Datafeed/API streaming | Pago | Tempo real + histórico | Mais voltado a trading do que a backtest acadêmico |

**Avaliação crítica (custo-benefício):** o mercado de opções brasileiro tem liquidez fortemente concentrada (PETR4, VALE3, índice e poucos bancos). Construir uma superfície de IV/skew/gamma cross-sectional para todo o Ibovespa é **inviável por falta de liquidez**, não por falta de dados. Recomendação: (a) **não tornar opções uma fonte obrigatória**; (b) se incluir, calcular IV/gregas a partir do COTAHIST via **rb3 (gratuito)** apenas para PETR4/VALE3/IBOV, gerando features de "atenção via volatilidade" (nível de IV, IV rank, skew) só para esses ativos líquidos; (c) OPLAB é a alternativa paga de menor custo (a partir de R$180/ano) se quiser IV histórica pronta, lembrando que a API só está no plano PRO (~R$1.500/ano) e é restrita a uso pessoal.

---

### Categoria 3 — Google Trends (atenção)

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **pytrends** | Biblioteca Python (não oficial) | Gratuito | Semanal (janela 5 anos); diário (janelas <9 meses); escala 0–100 relativa | `TrendReq().build_payload(kw_list=[...], geo="BR")`. Repositório arquivado (abr/2025); 429/CAPTCHA frequentes; sem manutenção |
| **Google Trends API oficial** | API (alpha) | Acesso restrito/alpha | Janela móvel de 1.800 dias (~5 anos), agregações diária/semanal/mensal/anual, dados até ~2 dias atrás, escala consistente entre chamadas | Anunciada em **24 de julho de 2025** (Daniel Waisberg e Hadas Jacobi, Google Search Central): "the Google Trends API is here! ... available only to a very limited number of testers". Ainda não é opção de produção |
| **SerpApi / ScrapingBee / Apify** | API paga (proxy) | SerpApi ~US$75/mês; Apify pay-per-use ~US$0,005/query | Mesma do Trends, com proxies | Alternativas robustas a 429; úteis se pytrends falhar em escala |

**Observações práticas (críticas para o código):** (1) a escala 0–100 é **relativa à janela e ao conjunto de termos** — duas chamadas não são diretamente comparáveis; fixe uma janela e um termo-âncora ao montar painéis; (2) termos com <~50 buscas/mês retornam zeros (política do Google); (3) para histórico longo semanal use janela de 5 anos; para granularidade diária é preciso "costurar" janelas curtas com reescalonamento; (4) implemente retry com backoff e rotação de sessão. Para os termos macro (Selic, inflação, dólar, crise, recessão, juros) e nomes/tickers de empresas, use `geo="BR"` e `hl="pt-BR"`.

---

### Categoria 4 — Dados macroeconômicos brasileiros

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **BCB SGS (python-bcb)** | Biblioteca + API REST | Gratuito | Diária/mensal conforme série; histórico longo | `from bcb import sgs; sgs.get({'selic':432,'cdi':12,'ipca':433}, start=...)`. Códigos: Selic meta 432, Selic diária 11, CDI 12, IPCA mensal 433, IGP-M 189, INPC 188. A API REST limita consultas a janelas de 10 anos (desde mar/2025) |
| **BCB PTAX/câmbio (python-bcb)** | Biblioteca (OData/webscraping) | Gratuito | Diário desde 1984 (USD); ~10 moedas | `from bcb import currency; currency.get("USD", start=...)` ou classe `PTAX` (boletins com 5 cotações/dia) |
| **BCB Expectativas/Focus (python-bcb)** | Biblioteca (OData) | Gratuito | Semanal (boletim Focus); ~130 instituições | `Expectativas().get_endpoint("ExpectativasMercadoAnuais")`. Útil como feature macro forward-looking |
| **IBGE SIDRA (sidrapy)** | Biblioteca + API | Gratuito (sem chave) | Mensal/trimestral; IPCA, PIB, PMC etc. | `sidrapy.get_table(table_code="1419"/"7060", ...)` para IPCA; PIB e varejo em outras tabelas. Endpoint `apisidra.ibge.gov.br` |
| **IPEADATA (ipeadatapy)** | Biblioteca + API | Gratuito | Amplo histórico macro BR e internacional | `ipeadatapy`; consolida séries de difícil acesso |
| **Tesouro Nacional / Tesouro Direto** | Download/API | Gratuito | Preços e taxas de títulos públicos | Útil para curva de juros e taxa livre de risco |

**Recomendação:** `python-bcb` (SGS + PTAX + Expectativas) cobre praticamente todos os termos macro do projeto; complementar com `sidrapy` para IPCA/PIB detalhado. Tudo gratuito, sem cadastro, ótima qualidade.

---

### Categoria 5 — Sentimento de notícias do mercado financeiro brasileiro

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **GDELT 2.0 DOC API (`gdeltdoc`)** | API + biblioteca Python | Gratuito | Janela móvel ~3 meses na DOC API; arquivo completo desde 1979 (via BigQuery/arquivos); suporta português (BR e EU) | `from gdeltdoc import GdeltDoc, Filters` com `country="BR"` e idioma PT; oferece `timelinetone` (tom -100 a +100) e volume. Traduz 65 idiomas |
| **NewsAPI** | API REST | Freemium (limites baixos no grátis) | Notícias recentes | Filtro por fonte/idioma; histórico limitado no plano grátis |
| **RSS + scraping (InfoMoney, Valor, Money Times, E-Investidor, CNN Money)** | RSS/scraping (`feedparser`, `newspaper3k`) | Gratuito | Depende do feed; histórico via web.archive.org | `feedparser.parse(feed_url)` + `newspaper3k` para texto. Para histórico, usar Wayback Machine (abordagem usada em projetos brasileiros de NLP de mercado, ex.: scraping de InfoMoney/UOL via web.archive.org) |
| **LLM para gerar sentimento** | API (Claude/GPT) ou modelo local (FinBERT-PT) | Variável (LLM pago) / FinBERT gratuito | — | Aplicar LLM/FinBERT sobre manchetes raspadas; abordagem validada em papers GDELT+FinBERT para alpha macro |
| **X/Twitter (Pai 2018)** | API paga | Pago: pay-per-use US$0,005/leitura, cap 2M/mês; sem tier grátis novo desde fev/2026 | Limitada | **Inviável a baixo custo em 2026**; tier gratuito descontinuado; substituir o sinal de Twitter por Google Trends + GDELT |

**Recomendação:** usar **GDELT** como espinha dorsal (gratuito, série longa, suporta português, já entrega tom) + **RSS/scraping das fontes BR** processados por **LLM/FinBERT-PT** para sentimento por ticker. **Abandonar o Twitter** como no Pai (2018): em 2026 o custo/restrição da X API o torna inviável para um desafio; o Google Trends já cobre o papel de "atenção do varejo".

---

### Categoria 6 (Adicional) — Enriquecedores: fluxo, consenso e fundamentos

#### 6a. Fluxo de capital estrangeiro vs local na B3 (vantagem específica do Brasil; sem equivalente americano direto)

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **B3 (oficial)** | Download/boletim diário | Gratuito | Participação por tipo de investidor; boletins diários esparsos antes de 2008 | Página "Dados de mercado / participação por investidor"; houve revisão metodológica em 2025 (dados revistos desde 2018) |
| **dadosdemercado.com.br** | API REST | Freemium | Fluxo de investimento desde 2010 | Endpoint de investidores estrangeiros (`/v1/...`) |
| **Elos Ayta / Quantum Finance** | Consultorias (dados compilados) | Pago/parcial | Séries de fluxo | Referências de mercado citadas pela imprensa |

#### 6b. Consenso de analistas (adaptação do TrueBeats/IBES)

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **Investing.com** | Web (scraping) | Gratuito | Preço-alvo 12m + recomendação consensual por ação BR | Páginas "consensus-estimates" por ticker |
| **StatusInvest Forecast** | Módulo pago | **R$11,90/mês (Apenas Brasil); R$20,10/mês (Brasil+EUA); R$15,90/mês (Apenas EUA)** | Preço médio-alvo + indicação (comprar/vender/aguardar) com base em consenso de casas | Plataforma; sem API |
| **LSEG/Refinitiv I/B/E/S** | Workspace/Feed/API | Pago institucional (sob cotação) | +23.400 empresas, desde 1987 (intl), inclui Brasil; escala 1–5 | "Gold standard"; acesso acadêmico via assinatura institucional |
| **Bloomberg** | Terminal | Pago (~US$30 mil/ano/usuário, valor de mercado) | Consenso + preço-alvo (EE/ANR) | Terminal |
| **Economática / Comdinheiro** | Terminal/API | Pago B2B (sob cotação) | Ampla | Usuário já conhece Economática |

#### 6c. Dados fundamentalistas (para construir surpresas/revisões à la TrueBeats e features de valor para o LightGBM)

| Fonte | Tipo de acesso | Custo | Cobertura | Como obter |
|---|---|---|---|---|
| **CVM Dados Abertos (DFP/ITR)** | Download (.zip/.csv) + libs | Gratuito | Demonstrações trimestrais/anuais desde ~2009/2011 | `dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{DFP,ITR}/`; bibliotecas `cvm` (pycvm) e scripts pandas |
| **Fundamentus (libs Python)** | Scraping via biblioteca | Gratuito | Indicadores atuais + históricos | `import fundamentus; fundamentus.get_resultado()`; também `pyFundamentus` |
| **brapi.dev (módulos)** | API | Freemium | BP/DRE/DFC desde 2009 (plano superior) | `?modules=...`; dados da CVM normalizados |
| **bolsai / dadosdemercado** | API | Freemium/pago | 27 indicadores calculados (TTM) | APIs REST que entregam P/L, ROE, EV/EBITDA etc. prontos |
| **Status Invest** | Scraping | Gratuito | Indicadores fundamentalistas | Scraping |

---

## Síntese — Gratuito/viável já em Python vs. custo/esforço maior

**Pronto para uso imediato e gratuito em Python (espinha dorsal da ADFS):**
- Preço/volume: `rb3` (COTAHIST), `yfinance`, `brapi.dev` (freemium)
- Macro: `python-bcb` (SGS, PTAX, Focus), `sidrapy`, `ipeadatapy`
- Atenção: `pytrends`
- Sentimento: `gdeltdoc` (GDELT) + `feedparser`/`newspaper3k` + FinBERT-PT/LLM
- Fluxo estrangeiro: B3 / `dadosdemercado`
- Fundamentos: CVM (`cvm`/pandas), `fundamentus`

**Exige custo OU esforço de scraping/cálculo maior:**
- Opções (IV/skew/gregas): grátis mas trabalhoso via rb3+oplib (cálculo próprio); pago e mais simples via OPLAB (R$180–1.500/ano, API só no PRO, uso pessoal) ou opcoes.net.br
- Consenso de analistas: grátis via scraping do Investing.com (frágil); barato via StatusInvest Forecast (R$11,90–20,10/mês); caro via LSEG/Bloomberg/Economática/Comdinheiro (B2B)
- X/Twitter: pago e inviável a baixo custo — descartar

## Recommendations

**Estágio 1 — Núcleo gratuito (montar primeiro; cobre ~90% da estratégia):**
1. Preço/volume: `rb3` (COTAHIST, universo + séries longas) + `yfinance`/`brapi.dev` para validação e dados ajustados.
2. Macro: `python-bcb` (SGS códigos 432/11/12/433/189, PTAX USD, Focus) + `sidrapy` (IPCA/PIB) + `ipeadatapy`.
3. Atenção: `pytrends` (`geo="BR"`), com retry/backoff; fixar janela e termo-âncora para comparabilidade.
4. Sentimento: `gdeltdoc` (country=BR, PT, `timelinetone`) + RSS/scraping (`feedparser`+`newspaper3k`) processados por LLM/FinBERT-PT.
5. Enriquecedores gratuitos: fluxo estrangeiro (B3/dadosdemercado) + fundamentos (CVM via `cvm`/pandas; `fundamentus`).

**Estágio 2 — Adicionar se houver tempo/orçamento:**
6. Consenso de analistas: começar com scraping do **Investing.com** (gratuito); se precisar de qualidade/estabilidade, **StatusInvest Forecast (R$11,90/mês Apenas Brasil)**.
7. Opções (somente PETR4/VALE3/IBOV): calcular IV/skew/gregas a partir do COTAHIST via `rb3`+`oplib` (gratuito) ou assinar **OPLAB** (a partir de R$180/ano; API exige plano PRO ~R$1.500/ano) se quiser IV histórica pronta.

**O que NÃO fazer:** não depender de X/Twitter (caro/inviável em 2026); não tentar superfície de opções cross-sectional para todo o Ibovespa (liquidez insuficiente); não usar Alpha Vantage como fonte primária BR (cobertura fraca); não depender de MetaTrader5 para backtest >5 anos (histórico curto).

**Benchmarks que mudam a decisão:** se o backtest exigir >10 anos diário no universo completo → priorizar rb3/COTAHIST sobre yfinance/MT5. Se o sinal de consenso de analistas mostrar poder preditivo material no estudo (à la TrueBeats, cujo IC no paper original ficou na faixa 0,003–0,010) → justificar custo de LSEG/Bloomberg/Economática; caso contrário, ficar no proxy gratuito. Se pytrends sofrer bloqueios sistemáticos (429) que inviabilizem a coleta → migrar para SerpApi/Apify pay-per-use, ou aguardar a abertura da Google Trends API oficial (em alpha desde jul/2025).

## Caveats
- **Reprodutibilidade:** COTAHIST não é ajustado por proventos/desdobramentos — é preciso aplicar ajuste próprio para retornos; yfinance/brapi já entregam ajustado, podendo divergir entre fontes (documentar a escolha no relatório do desafio, que valoriza backtest replicável).
- **Survivorship bias / small caps:** a composição do Ibovespa muda no tempo; reconstrua a carteira teórica histórica (rb3 `b3-indexes-theoretical-portfolio`) para evitar look-ahead. yfinance e fundamentos têm lacunas para small caps.
- **Google Trends:** valores são relativos e não comparáveis entre chamadas; repositório pytrends arquivado (abr/2025) e sujeito a quebras; API oficial ainda em alpha restrito (anunciada 24/jul/2025).
- **Opções:** liquidez concentrada limita severamente a aplicabilidade cross-sectional; trate como sinal restrito a poucos ativos.
- **Fluxo estrangeiro:** divulgação com defasagem e mudança metodológica da B3 em 2025 (revisão desde 2018) — cuidado com quebras de série.
- **Consenso de analistas pago:** preços de Economática/Comdinheiro/LSEG/Bloomberg são B2B sob cotação, não públicos; estimativas de magnitude (ex.: ~US$30 mil/ano por terminal Bloomberg) são indicativas de mercado, não tabeladas.
- **LLM no pipeline:** o edital exige IA generativa em pelo menos uma etapa — a geração de features via LLM (RAG/DSPy/MIPRO, como no paper de Rasekhschaffe) e/ou o sentimento via LLM já satisfazem esse requisito, e a coerência metodológica com o artigo de referência fortalece a avaliação.