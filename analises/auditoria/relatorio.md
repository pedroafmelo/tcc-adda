# Auditoria de consistência — código × texto e texto × texto (ADDA, v6)

Feita em 27/11/2026 sobre o `artigo.tex` de 1.775 linhas (versão das 11:46, já com as listas pré-textuais coladas). Os números de linha valem para essa versão; os trechos são literais, para busca exata. Nada foi editado no repositório além desta pasta (`analises/auditoria/`).

## 0. Atualização de 27/11/2026 (depois da auditoria)

Corrigidos no código, sem editar o `artigo.tex`:
- **A-01:** as carteiras de Markowitz passaram a receber a mesma Σ do Black-Litterman (`alocacao/backtest_alternativos.py`); há teste de matriz positiva definida nos 53 meses. As três linhas de Markowitz mudaram (abaixo); todo o resto do backtest ficou idêntico, bit a bit.
- **B-14:** o `pesos.csv` grava o BL sem views com o sufixo `_sem_views`.
- **B-01:** o repositório ganhou a licença MIT (`LICENSE`).
- **B-26, B-34, B-35, B-45 e os números "sem arquivo de origem":** agora saem de `analises/covariancia_delta/`, `analises/features_escala/`, `analises/amostra_modelos/` e `analises/regime_descricao/episodios.py`.

Linhas novas da tab:carteiras (líquidas), para trocar no texto:

| Estratégia | Acum. | Anual. | Vol. | Sharpe | Drawdown | Giro |
|---|---|---|---|---|---|---|
| Markowitz, mínimo risco | +56,8% (era +57,3%) | +10,7% (+10,8%) | 14,5% (14,0%) | −0,06 (−0,07) | −16,4% (−15,5%) | 0,04 (0,05) |
| Markowitz, máximo retorno | −5,2% (era +2,0%) | −1,2% (+0,5%) | 22,6% (20,4%) | −0,48 (−0,47) | −26,1% (−22,3%) | 0,08 (0,08) |
| Markowitz, máximo Sharpe | +21,2% (era +19,7%) | +4,4% (+4,2%) | 17,3% (16,8%) | −0,37 (−0,40) | −18,2% (−18,8%) | 0,07 (0,07) |

No texto, `vão de +2,0\% a +57,3\%` passa a `vão de $-$5,2\% a +56,8\%`. A figura do retorno acumulado líquido foi regerada. A-02 (restrição de volatilidade da carteira de máximo retorno) continua valendo como descrição a acrescentar. As seções abaixo descrevem o estado anterior à correção.

## 1. Resumo

| Gravidade | Quantidade |
|---|---|
| A (crítico) | 18 |
| B (impreciso) | 71 |
| C (contradição interna ou referência cruzada) | 17 |

Todas as células das tabelas de resultado batem com as fontes da v6 (tab:carteiras, tab:ic-modelos, tab:ic-features, tab:config-final, tab:grade-sjm, tab:regime-estados, tab:ablacao, tab:decomposicao-regime, tab:atribuicao, tab:sensibilidade, tab:tempos). Os críticos estão na descrição do método e em frases de leitura, com uma exceção: um defeito no código das carteiras de Markowitz (A-01).

**Os cinco mais graves**

1. **A-01 e A-02 — carteiras de Markowitz.** O código entrega à Riskfolio uma covariância que não é positiva semidefinida (11 a 18 autovalores negativos por mês), e a de máximo retorno tem um limite de volatilidade que o texto não cita. Afeta as três linhas de Markowitz da tab:carteiras, a faixa "+2,0% a +57,3%" e a curva de máximo Sharpe da figura. Nenhuma carteira Black-Litterman é afetada.
2. **A-03 — ciclo mensal.** A ferramenta exige `train` e `regime` a cada atualização de dados (os artefatos ficam presos a um hash do conteúdo dos arquivos). O ciclo mensal real é de cerca de 2,9 min de máquina, não 49 s, e a tab:tempos classifica o retreino como "Anual" e o regime como "Uma vez".
3. **A-04 — MIPROv2 da 2ª rodada.** Sete das dez avaliações ficaram com nota 0,0 (chamadas que falharam). O texto diz "dez combinações" e "mesmo procedimento" entre rodadas.
4. **A-05 e A-06 — Baseline.** O momentum do código vai de t−12 a t−1 (o texto diz t−2), e a feature de tamanho é o negativo do logaritmo do valor de mercado, o que inverte a leitura "de +0,013 para −0,094".
5. **A-07 — Newey-West.** O subperíodo de 17 meses usa duas defasagens, não três. Com três, o t da Structured em 2025–2026 seria 4,06 em vez de 3,27.

**Testes:** a suíte inteira foi rodada nesta auditoria: 416 testes, todos passam (142 s). O texto diz 368 (A-11).

**TeX:** não há TeX instalado na máquina. A Parte 4 foi feita por busca no arquivo: nenhum `\ref` indefinido e nenhum label duplicado; 12 labels nunca citados (C-07).

---

## 2. Achados

Formato: ID · seção · linha. "Trecho" é cópia literal do `.tex`. Em "Troca", quando só aparece o texto novo, ele substitui o trecho inteiro.

### 2.1 Gravidade A (crítico)

### A-01 · 5.2.4 Desempenho econômico das carteiras · linha 1463
- **Trecho:** `As carteiras de Markowitz com médias históricas vão de +2,0\% a +57,3\%`
- **Código:** `alocacao/backtest_alternativos.py:33,54,77` passam `retorno_realizado.cov()` (covariância par a par do pandas) direto à Riskfolio, sem a projeção e o encolhimento que o Black-Litterman recebe em `alocacao/covariancia.py:78-82`. A matriz tem de 11 a 18 autovalores negativos em cada um dos 53 meses. A Riskfolio calcula a raiz da matriz, que sai complexa, e passa a otimizar com os autovalores em módulo: a restrição de volatilidade da carteira de máximo retorno fecha em √(w'|Σ|w) nos 53 meses e em nenhum em √(w'Σw).
- **Afetado:** as 18 células das linhas "Markowitz, mínimo risco", "máximo retorno" e "máximo Sharpe" da tab:carteiras; a faixa "+2,0% a +57,3%"; a curva de máximo Sharpe da fig:retorno-acumulado. Nenhuma carteira Black-Litterman.
- **Impacto estimado (sem rodar):** pequeno a moderado. Nos pesos oficiais, o risco que o otimizador viu difere do verdadeiro em até 5% do desvio em 2022 (mínimo risco em jan/2022: 3,89% contra 3,69% ao mês) e menos de 1% em 2026. A ordem (mínimo risco muito acima de máximo retorno) dificilmente muda; os valores exatos mudam.
- **Troca:** não corrigi o código. Se a tabela ficar como está, declare na nota: substitua `As carteiras de Markowitz usam o mesmo teto de 10\% por ativo.` por `As carteiras de Markowitz usam o mesmo universo, o mesmo teto de 10\% por ativo e médias e covariâncias históricas em janela expansiva, sem a correção e o encolhimento aplicados no Black-Litterman. A de máximo retorno limita a volatilidade à do Ibovespa, e a de máximo Sharpe usa o CDI médio como taxa livre de risco.`

### A-02 · 5.2.4 Desempenho econômico das carteiras · linha 1463
- **Trecho:** `apenas pela troca do objetivo`
- **Código:** `alocacao/backtest_alternativos.py:56`, `model_ret.upperdev = retorno_ibov.std()`: a carteira de máximo retorno maximiza a média histórica com volatilidade limitada ao desvio histórico do Ibovespa. A restrição fica ativa nos 53 meses (6 a 9 ativos no teto; sem ela seriam 10 ativos a 10%). A de mínimo risco tem piso de retorno (`:35`), nunca ativo. A de máximo Sharpe usa o CDI médio como taxa livre de risco (`:73`).
- **Troca:** `pela troca do objetivo (a de máximo retorno com a volatilidade limitada à volatilidade histórica do Ibovespa)`

### A-03 · 5.1 Avaliação operacional e 3.1 Arquitetura · linhas 582, 1256, 1258, 1272
- **Trecho:** `Anual & Retreino dos modelos de previsão & 2,0 min \\` · `Uma vez & Ajuste do modelo de regimes & 7,9 s \\` · `consome cerca de 49 segundos de processamento por mês` · `Uma vez por ano, o retreino dos modelos acrescenta cerca de 2 minutos.` · `e usa os \textit{outputs} do ciclo de pesquisa sem alterá-los`
- **Código:** `adda/configuracao.py:242-252` (`hash_treino_dados` = SHA-256 do bloco `treino`, dos nomes em `dados` e dos bytes de cada arquivo de dados). `adda/artefatos.py:159-170` recusa carregar modelos e SJM se o hash não bater e manda rodar `train` e `regime`. Como o `update-data` grava arquivos novos e o usuário aponta um YAML novo para eles, todo mês com dados novos exige `train` e `regime` antes do `allocate`. O `README.md` (seção "Meses futuros") lista exatamente essa sequência. A medição de 23/11 não esbarrou nisso porque o `allocate` rodou com os dados oficiais (`analises/tempos_etapas/rodar_cli.py:8-11`).
- **Conta:** 18,8 + 18,9 + 117,5 + 7,9 + 11,2 = 174,3 s ≈ 2,9 min por mês (`analises/tempos_etapas/cli.jsonl`), contra 48,9 s.
- **Troca (corrigir o texto; a alternativa é mudar a trava no código):**
  - substitua `Anual & Retreino dos modelos de previsão & 2,0 min \\` por `Mensal & Retreino dos modelos de previsão (exigido a cada atualização dos dados) & 2,0 min \\`
  - substitua `Uma vez & Ajuste do modelo de regimes & 7,9 s \\` por `Mensal & Ajuste do modelo de regimes (exigido a cada atualização dos dados) & 7,9 s \\`
  - substitua `consome cerca de 49 segundos de processamento por mês, somando a extração das séries macroeconômicas, do VIX e dos fatores, a importação dos dados da Economatica e a geração da carteira com o relatório` por `consome cerca de 2,9 minutos de processamento por mês, somando a extração das séries macroeconômicas, do VIX e dos fatores, a importação dos dados da Economatica, o retreino dos modelos, o ajuste do modelo de regimes e a geração da carteira com o relatório`
  - substitua `Uma vez por ano, o retreino dos modelos acrescenta cerca de 2 minutos.` por `O retreino e o ajuste de regimes entram nessa conta porque os artefatos ficam vinculados ao conteúdo dos arquivos de dados, e cada atualização exige refazê-los.`
  - substitua `e usa os \textit{outputs} do ciclo de pesquisa sem alterá-los` por `e reaproveita as \textit{features} e os hiperparâmetros aprovados no ciclo de pesquisa, refazendo o treino e o ajuste de regimes quando os dados mudam`

### A-04 · 4.4 Geração e seleção de features · linhas 886, 1312
- **Trecho:** `ele se limita à avaliação de dez combinações a partir da soma do IC médio com o Sharpe na janela de descoberta.` · `Com o mesmo modelo de linguagem e o mesmo procedimento, as duas rodadas`
- **Arquivo:** `mega_brain/candidates/dspy_programa_v3_r2/program.pkl`, atributo `trial_logs`: notas 5,26; 50,9; −69,19; 33,76 e depois sete 0,0 seguidos (tentativas 5 a 11). Na rodada 1 as onze notas são diferentes de zero. `mega_brain/candidates/custos_v3.jsonl`: 20 chamadas do MIPRO na rodada 2 contra 44 na rodada 1. `analises/geracao_llm/resultado.md:6-7` registra que a compilação "caiu por falta de crédito". O 0,0 é a nota de falha do avaliador do DSPy; a métrica do projeto devolve −1,0 para candidata inválida (`mega_brain/dspy_pipeline.py:136,141`).
- **Afetado:** as 30 candidatas da DSPy na rodada 2 (uma entrou no Top-10: id 116, presente na DSPy e na Combined), a linha DSPy da tab:composicao-pool e o 0,15 da variabilidade entre rodadas. Os números do texto continuam batendo com os artefatos; muda a descrição do procedimento.
- **Troca:**
  - substitua `ele se limita à avaliação de dez combinações a partir da soma do IC médio com o Sharpe na janela de descoberta.` por `ele se limita à avaliação de dez combinações a partir da soma do IC médio com o Sharpe na janela de descoberta. Na segunda rodada, sete das dez avaliações não foram concluídas por falta de crédito na API e ficaram com nota zero, de modo que o \textit{prompt} dessa rodada foi escolhido entre três combinações e o programa inicial.`
  - substitua `Com o mesmo modelo de linguagem e o mesmo procedimento, as duas rodadas` por `Com o mesmo modelo de linguagem e o mesmo procedimento, exceto pela otimização incompleta do \textit{prompt} da DSPy na segunda rodada, as duas rodadas`

### A-05 · 4.4 Geração e seleção de features · linhas 888, 967
- **Trecho:** `entre os fechamentos de t−12 e t−2` · `Retorno acumulado entre os fechamentos de $t-12$ e $t-2$`
- **Código:** `mega_brain/baseline.py:22`, `y.shift(1)/y.shift(12) - 1`: preço(t−1)/preço(t−12) − 1, onze retornos mensais, pulando o mês t.
- **Troca:** substitua `entre os fechamentos de t−12 e t−2` por `entre os fechamentos de $t-12$ e $t-1$`; substitua `Retorno acumulado entre os fechamentos de $t-12$ e $t-2$` por `Retorno acumulado entre os fechamentos de $t-12$ e $t-1$`

### A-06 · 4.4 e 5.2.1 Features · linhas 888, 1308
- **Trecho:** `o valor de mercado, o retorno sobre o patrimônio líquido` · `o valor de mercado inverte o sinal, de +0,013 para $-$0,094`
- **Código:** `mega_brain/baseline.py:50`, `return -np.log(panel["valor_mercado"])`. Os ICs +0,0127 e −0,0939 (`analises/ic_features/resultado.csv`, id 2) são os do negativo do valor de mercado: na descoberta as menores renderam um pouco mais; na avaliação, as maiores.
- **Troca:** substitua `o valor de mercado, o retorno sobre o patrimônio líquido` por `o negativo do logaritmo do valor de mercado (maior para as empresas menores), o retorno sobre o patrimônio líquido`; substitua `o valor de mercado inverte o sinal, de +0,013 para $-$0,094` por `o tamanho (negativo do logaritmo do valor de mercado) inverte o sinal, de +0,013 para $-$0,094, ou seja, as empresas maiores passam a render mais`

### A-07 · 5.2.2 Previsões · linha 1317
- **Trecho:** `com três defasagens, que corrige`
- **Código:** `modelagem/avaliacao.py:55`, `defasagens = int(np.floor(4 * (n / 100) ** (2 / 9)))`: 3 para n = 72 e n = 53, e 2 para n = 17. A coluna "2025 a 2026" da tab:ic-modelos (t de 0,34; 3,27; 0,36; 1,76) só se reproduz com 2 defasagens; com 3 seria 0,32; 4,06; 0,36; 1,81. O "t = 1,76" citado em 5.2.5 também é de 2 defasagens. Na atribuição (n = 53) são 3 (`analises/atribuicao/rodar.py:50-51`), então a frase da seção 5.2.7 está certa.
- **Troca:** `com o número de defasagens dado pela regra $\lfloor 4(n/100)^{2/9} \rfloor$ (três na validação e na avaliação e duas no subperíodo de 17 meses), que corrige`

### A-08 · 4.3 Universo e dados e 4.7 Alocação · linhas 802, 1154
- **Trecho:** `O filtro de liquidez exclui, em cada mês, as ações com volume financeiro negociado inferior a R\$ 50 milhões, cujos preços podem distorcer as estimativas dos modelos. O outro, aplicado apenas na alocação, exige ao menos 24 meses de histórico de retornos, o que evita` · `que passam pelo filtro de liquidez (subseção~\ref{sec:dados}), além de possuírem ao menos 24 meses de histórico de retornos`
- **Código:** `alocacao/covariancia.py:18-32`: o filtro não tira a ação do mês; anula o retorno do mês t quando o volume de t−1 ficou abaixo de 50.000 (R$ mil). Esse retorno só é usado na alocação (`alocacao/backtest.py:123`, `adda/alocar.py:125`). A ação só sai se sobrarem menos de 24 retornos válidos (`covariancia.py:45-56`). No treino e na pontuação das features não há filtro de volume (`mega_brain/runner.py:64-72`, `modelagem/dados.py:64-72`).
- **Efeito medido:** na avaliação, 5 ativos-mês saem por efeito do filtro na contagem dos 24 meses e 132 por histórico curto.
- **Troca:**
  - substitua `O filtro de liquidez exclui, em cada mês, as ações com volume financeiro negociado inferior a R\$ 50 milhões, cujos preços podem distorcer as estimativas dos modelos. O outro, aplicado apenas na alocação, exige ao menos 24 meses de histórico de retornos, o que evita` por `Ambos atuam apenas na alocação. O filtro de liquidez descarta, do histórico de retornos de cada ação, os meses precedidos por um mês com volume financeiro negociado inferior a R\$ 50 milhões, cujos preços podem distorcer a estimativa da matriz de covariância. O outro exige ao menos 24 meses de retornos válidos, já descontados os meses descartados pelo primeiro, o que evita`
  - substitua `que passam pelo filtro de liquidez (subseção~\ref{sec:dados}), além de possuírem ao menos 24 meses de histórico de retornos` por `que possuem ao menos 24 meses de retornos válidos, sem contar os meses descartados pelo filtro de liquidez (subseção~\ref{sec:dados})`

### A-09 · 4.5 Previsão de retornos · linha 998
- **Trecho:** `um universo de 70 a 90 ativos por mês`
- **Dados:** contagem de membros do índice por mês no painel da v6 (`data/raw/economatica/composicao_ibov.parquet`): mínimo 58 (set/2016), máximo 93 (dez/2021), mediana 70; 98 dos 199 meses têm menos de 70. Contradiz o próprio texto da seção 4.3 ("mediana de 70 membros por mês").
- **Troca:** `um universo de 58 a 93 ativos por mês (mediana de 70)`

### A-10 · 4.3 Universo e dados · linha 871
- **Trecho:** `Já o volume negociado, por ser uma série de fluxo, é somado.`
- **Código:** `mega_brain/painel.py:249-275`: preço e volume já vêm mensais da Economatica (`preco_volume.parquet`, coluna `Data` = `Jan-2008`...). Não há soma. O próprio quadro:fontes-dados diz "Mensal".
- **Troca:** `Já o preço e o volume negociado das ações são exportados da Economatica em frequência mensal e não passam por agregação.`

### A-11 · 3.6 Dados e reprodutibilidade · linha 702
- **Trecho:** `a solução conta com 368 testes`
- **Repositório:** `pytest` coleta e passa 416 testes (rodado nesta auditoria). Um deles está em arquivo ainda não commitado (`tests/alocacao/test_detalhar_mes.py`); sem ele seriam 415.
- **Troca:** `a solução conta com 416 testes`

### A-12 · 3.4 Relatório mensal · linha 678
- **Trecho:** `(decisão em 07/2026)`
- **Arquivo:** `saidas/v6/2026-06/relatorio_mensal.png` (a única com esse nome no repositório) mostra "Decisão: jun/2026 · Carteira para jul/2026"; `saidas/v6/2026-06/carteira.json`: `"mes_decisao": "2026-06"`. Uma decisão em 07/2026 com regime nem é possível com os dados congelados (`tests/adda/test_dashboard.py:303-307`).
- **Troca:** `(decisão em 06/2026, carteira para 07/2026)`

### A-13 · 3.3 Configuração · linha 667
- **Trecho:** `(como as citadas na seção 4.5)`
- **Texto e código:** a seção 4.5 é "Previsão de retornos" e não cita faixas. As faixas citadas no texto estão em 3.5 e são as dos controles do dashboard (g de 1 a 6, teto de 3% a 30%, custo de 0 a 100 bps; `adda/dashboard/app.py:271-275`). As da validação são outras (`adda/configuracao.py:29-37`): g em [1, 10], τ e teto em (0, 1], custo em [0, 5%), volume ≥ 0, δ de contingência > 0, histórico ≥ 12 meses.
- **Troca:** `(fator de regime entre 1 e 10, $\tau$ e teto por ativo entre 0 e 1, custo por perna inferior a 5\%, volume mínimo não negativo, aversão ao risco de contingência positiva e histórico mínimo de 12 meses)`

### A-14 · 5.1 Avaliação operacional · linha 1274
- **Trecho:** `chegou sem as 65 ações do setor financeiro` · `Como o setor financeiro representa cerca de 29\% do Ibovespa`
- **Arquivo:** em `data/raw/economatica/acoes_completo.parquet`, 65 é o número de ativos do subsetor "Intermediários financeiros" (o setor "Financeiro" inteiro tem 162). Nove dos 65 estão no universo e explicam a cobertura de 94,1%. Em jul/2026 esse subsetor pesa 19,3% do Ibovespa; 29,0% é o setor inteiro, que não faltou todo. O export foi descartado: isto é reconstrução pelo snapshot em uso.
- **Troca:** substitua `chegou sem as 65 ações do setor financeiro` por `chegou sem as 65 ações do subsetor de intermediários financeiros, nove delas pertencentes ao universo do estudo`; substitua `Como o setor financeiro representa cerca de 29\% do Ibovespa` por `Como esse subsetor representa cerca de 19\% do Ibovespa`

### A-15 · 5.2.8 Análise de sensibilidade · linha 1614
- **Trecho:** `varia, sempre com poucos pontos percentuais de diferença, enquanto`
- **Arquivo:** `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md`: com 50 bps a Baseline fica 8,5 pontos abaixo da referência (46,8% contra 55,3%); com 100 bps, 19,0 pontos (30,5% contra 49,5%).
- **Troca:** `varia, com poucos pontos percentuais de diferença no fator de regime e no teto (no custo, a \textit{Baseline} chega a 19,0 pontos abaixo da referência com 100 \textit{bps}), enquanto`

### A-16 · 5.2.7 Atribuição de performance · linha 1569
- **Trecho:** `Nenhuma configuração gera $\alpha$ positivo significativo, nas regressões contra os fatores clássicos ou estendidos.`
- **Arquivo:** `analises/atribuicao/resultado.csv`: BL sem views (= Structured), sem regime, bruto, modelo estendido: α = +0,168% ao mês, t = 2,11, p = 0,035. No líquido o mesmo caso dá t = 1,92.
- **Troca:** `Nenhuma configuração gera $\alpha$ líquido positivo e significativo a 5\%, nas regressões contra os fatores clássicos ou estendidos.`

### A-17 · 4.3 Universo e dados (quadro:fontes-dados) · linha 837
- **Trecho:** `Elaboração própria & Diária & 2010-02 &`
- **Arquivo:** `data/raw/fatores/fatores_2026-11-21.parquet` começa em 2010-03-01. O próprio texto usa "mar/2010" na legenda da fig:fatores_acumulado e "março de 2010" no treino do regime.
- **Troca:** `Elaboração própria & Diária & 2010-03 &`

### A-18 · 4.3 Universo e dados (quadro:fontes-dados) · linha 835
- **Trecho:** `VIX & CBOE, via Yahoo Finance & Diária & 2010-01 &`
- **Arquivo:** `data/raw/vix/vix_2026-07-07.parquet` vai de 1990-01-02 a 2026-07-07 (`data_extraction/vix.py:27`, `period="max"`). As outras linhas do quadro usam o início do arquivo bruto (2008-01, 2009-01), não o do painel.
- **Troca:** `VIX & CBOE, via Yahoo Finance & Diária & 1990-01 &`

---

### 2.2 Gravidade B (impreciso)

### B-01 · 1.2 Justificativas · linha 462
- **Trecho:** `com base em código aberto`
- **Repositório:** não há arquivo de licença na raiz. Sem licença, o código é disponibilizado, mas não é "aberto".
- **Troca:** acrescentar uma licença ao repositório ou usar `com base em código-fonte disponibilizado`

### B-02 · 2.2 Ferramentas de coleta · linha 542
- **Trecho:** `As séries elaboradas pelo autor possuem correlação entre 0,85 e 0,98`
- **Arquivo:** `regime/comparar_fatores_nefin.py:22` compara só quatro fatores: Mkt−Rf 0,983; SMB 0,852; HML 0,926; WML 0,910 (`regime/resultados_v2/fatores_vs_nefin.md`). IML e BAB não foram comparados.
- **Troca:** `As séries de mercado, tamanho, valor e \textit{momentum} elaboradas pelo autor possuem correlação mensal entre 0,85 e 0,98`

### B-03 · 2.2 Ferramentas de coleta · linha 542
- **Trecho:** `hospedado no \textit{Supabase}`
- **Código:** nenhuma ocorrência de "supabase" no repositório. O código atual baixa de um endpoint público (`data_extraction/config.py:97`, hospedado no Railway). Sem fonte.
- **Troca:** confirmar a hospedagem; se for descrever o código atual, substitua `foram extraídos de um banco de dados de elaboração própria hospedado no \textit{Supabase}` por `foram extraídos de uma base de elaboração própria, disponibilizada por um endereço público`

### B-04 · 2.4 LLMs · linha 572
- **Trecho:** `e o esforço definido foi alto`
- **Código:** `mega_brain/dspy_pipeline.py:58-60`: `dspy.LM(MODELO, ..., max_tokens=8192, cache=False)`, sem parâmetro de esforço. O "alto" é o padrão da API. Na Structured o esforço médio é explícito (`structured_prompting.py:97-100`).
- **Troca:** `e o esforço ficou no padrão da API, que é alto`

### B-05 · 2.4 LLMs · linha 572
- **Trecho:** `Ao todo, a geração exigiu 204 requisições, com custo aproximado de US\$ 12`
- **Arquivo:** `custos_v3.jsonl` tem 204 linhas e `analises/geracao_llm/resultado.md:16` soma US$ 12,09, mas o próprio arquivo diz que é subestimado (as chamadas que falharam na rodada 2 não foram registradas; ver A-04).
- **Troca:** `Ao todo, a geração registrou 204 requisições concluídas, com custo aproximado de US\$ 12 (valor um pouco subestimado, porque as chamadas que falharam não foram contabilizadas)`

### B-06 · 3.2 Linha de comando · linha 661
- **Trecho:** `a carteira utiliza os modelos do último bloco anual treinado`
- **Código:** `adda/alocar.py:101-103`: usa o modelo do ano do mês e recusa se ele não existir ("não há modelo ... rode train"). Para jan/2027 a ferramenta pede `train`.
- **Troca:** `a carteira utiliza os modelos do bloco anual correspondente ao ano do mês`

### B-07 · 3.3 Configuração · linha 665
- **Trecho:** `O bloco de treino define as janelas de descoberta, de seleção e de avaliação.`
- **Arquivo:** `config/v6.yaml:24-29` tem também `inicio_holdout` e `fim_treino_sjm` (obrigatórios). Modelos e hiperparâmetros escolhidos ficam em `artefatos/v6/configuracao.json`, não no YAML.
- **Troca:** `O bloco de treino define as janelas de descoberta, de seleção e de avaliação, o início do subperíodo reportado à parte e o último mês usado no ajuste do modelo de regimes.`

### B-08 · 3.3 Configuração · linha 667
- **Trecho:** `A configuração oficial deste trabalho não pode ser alterada.`
- **Código:** não há trava sobre `config/v6.yaml`; há o comentário "Não edite" e testes que falhariam. A CLI aceita o bloco `alocacao` editado sem aviso.
- **Troca:** `A configuração oficial deste trabalho não deve ser alterada, e os testes de reprodução acusam qualquer mudança.`

### B-09 · 3.3 Configuração · linha 667
- **Trecho:** `janelas de seleção posteriores à de avaliação` · `e combinações inviáveis, como um teto por ativo que não permite investir todo o capital`
- **Código:** `adda/configuracao.py:171-178` recusa descoberta ou seleção que se sobreponham à avaliação. O teto inviável é verificado dentro do cálculo de cada mês (`alocacao/backtest.py:58-62`), não na validação inicial.
- **Troca:** substitua `janelas de seleção posteriores à de avaliação` por `janelas de descoberta ou de seleção que se sobreponham à de avaliação`; substitua `e combinações inviáveis, como um teto por ativo que não permite investir todo o capital` por `e, durante o cálculo de cada mês, combinações inviáveis, como um teto por ativo que não permite investir todo o capital`

### B-10 · 3.5 Dashboard · linha 687
- **Trecho:** `Cada simulação leva cerca de cinco segundos`
- **Arquivo:** o número só existe como texto fixo (`adda/dashboard/app.py:229`, `README.md:65`); não há medição. O registro de tempos dá 1,5 s por Black-Litterman na janela, e a simulação roda dois.
- **Troca:** `Cada simulação leva poucos segundos` (ou medir e citar)

### B-11 · 3.6 Dados e reprodutibilidade · linha 700
- **Trecho:** `estão organizadas em pastas com datas dentro do repositório`
- **Arquivo:** `data/raw/` tem pastas sem data (`economatica/`, `trends/`, `macro/`, `vix/`, `fatores/`); a data está no nome dos arquivos.
- **Troca:** `estão organizadas em arquivos identificados pela data da coleta dentro do repositório`

### B-12 · 3.6 Dados e reprodutibilidade · linha 700
- **Trecho:** `aos pesos no índice e aos fundamentos` · `e o relatório da conferência fica salvo junto com os dados`
- **Código:** `adda/conferencia.py:194-204` faz sete testes; o texto lista seis e omite o do retorno do Ibovespa. Quando o arquivo é recusado, a pasta é apagada com o relatório dentro (`adda/dados.py:78-86`); ele só fica salvo quando o arquivo é aceito.
- **Troca:** substitua `aos pesos no índice e aos fundamentos` por `aos retornos do Ibovespa, aos pesos no índice e aos fundamentos`; substitua `e o relatório da conferência fica salvo junto com os dados` por `e o motivo é informado ao usuário; quando o arquivo é aceito, o relatório da conferência fica salvo junto com os dados`

### B-13 · 3.6 Dados e reprodutibilidade · linha 702
- **Trecho:** `com tolerância de $10^{-9}$`
- **Código:** `tests/test_reproducao_v6.py:24,41`: 1e-9 em geral e 1e-6 nos `retorno_mensal` (910 dos 1.164 números), gravados com seis casas.
- **Troca:** `com tolerância de $10^{-9}$ ($10^{-6}$ nos retornos mensais, gravados com seis casas decimais)`

### B-14 · 3.2 Linha de comando (código, sem efeito no texto) · linha 647
- **Trecho:** `e grava tabelas, figuras e pesos`
- **Código:** `adda/backtest.py:187-193` grava em `pesos.csv` as carteiras com views e sem views sob o mesmo rótulo; os pesos de cada estratégia BL somam 2,0 por mês. Nenhum número do texto depende do arquivo.
- **Troca:** nenhuma no texto. Registrar para correção do código.

### B-15 · 4.3 Universo e dados · linha 800
- **Trecho:** `Dessas, 25 deixaram o índice antes de 2015 e, por isso, não apareceriam em um universo formado pela composição atual.`
- **Arquivo:** `composicao_ibov.parquet`: 79 membros em mai/2026. Num universo pela composição atual faltariam 168 − 79 = 89 ações, não 25.
- **Troca:** `Dessas, apenas 79 compunham o índice em maio de 2026; as outras 89, das quais 25 deixaram o índice antes de 2015, não apareceriam em um universo formado pela composição atual.`

### B-16 · 4.3 Universo e dados · linha 806
- **Trecho:** `de onde se obtém apenas a série do VIX`
- **Código:** vale para a esteira (`data_extraction/vix.py:27`). O S&P 500 usado na seção 5.2.3 também vem do yfinance (`analises/regime_descricao/rodar.py:18`) e fica sem fonte declarada.
- **Troca:** `de onde se obtém a série do VIX (e, apenas para a análise descritiva dos regimes, a do S\&P 500)`

### B-17 · 4.3 Universo e dados · linha 806
- **Trecho:** `As séries coletadas sem uso em nenhuma etapa foram descartadas.`
- **Código:** IGP-M e Selic diária continuam no painel e no schema enviado à LLM (`mega_brain/painel.py:57-59`); o IGP-M aparece em 4 candidatas, nenhuma aprovada. As tabelas do SIDRA são coletadas e não entram no painel.
- **Troca:** `Ficam fora do quadro as séries coletadas que não chegaram a nenhuma \textit{feature} aprovada nem a outra etapa (IGP-M, Selic diária e as tabelas do SIDRA).`

### B-18 · 4.3 Universo e dados (quadro:fontes-dados) · linha 833
- **Trecho:** `Câmbio (PTAX) & BCB (SGS) & Diária`
- **Código:** `data_extraction/macro.py:60-71` coleta o câmbio com `bcb.currency.get`, o módulo de moedas do python-bcb, e não pelo SGS.
- **Troca:** `Câmbio (PTAX) & BCB (PTAX) & Diária`

### B-19 · 4.3 Universo e dados · linha 873
- **Trecho:** `quando a data de divulgação não está disponível, adota-se o encerramento do trimestre acrescido de 90 dias. Esta informação está presente em 86,3\% dos 9.153 balanços da base`
- **Código:** `mega_brain/painel.py:24-25,363-366`: a contingência vale também quando a defasagem passa de 200 dias. A data está presente em 89,1% dos balanços; 86,3% é a fração com data presente e plausível.
- **Troca:** `quando a data de divulgação não está disponível ou é implausível (mais de 200 dias após o fim do trimestre), adota-se o encerramento do trimestre acrescido de 90 dias. A data de divulgação é válida em 86,3\% dos 9.153 balanços da base`

### B-20 · 4.3 Universo e dados (quadro:exemplo-trends) · linha 857
- **Trecho:** `petróleo, gás e biocombustíveis & subsetor`
- **Arquivo:** o termo consultado é `petróleo gás e biocombustíveis`, sem vírgula (`data_extraction/universo_ibovespa.csv`). Os cinco valores do quadro conferem.
- **Troca (opcional):** `petróleo gás e biocombustíveis & subsetor`

### B-21 · 4.4 Features · linha 884
- **Trecho:** `não pode ter correlação de Spearman igual ou superior a 0,95 com nenhuma das já aceitas`
- **Código:** `mega_brain/validation.py:164`: correlação em valor absoluto; "já aceitas" são só as da mesma rota e rodada (`runner.py:113-119`).
- **Troca:** `não pode ter correlação de Spearman, em valor absoluto, igual ou superior a 0,95 com nenhuma das já aceitas na mesma rota e rodada`

### B-22 · 4.4 Features · linha 886
- **Trecho:** `e cada chamada recebe também as justificativas das candidatas já aceitas, para que o modelo não repita ideias`
- **Código:** a DSPy recebe a mesma lista (`dspy_pipeline.py:83-89`; `runner.py:126`). Além disso, o MIPRO de cada rodada é compilado com as justificativas da Structured daquela rodada (`regeracao.py:74-87`).
- **Troca:** retirar a frase da descrição da Structured e acrescentar ao parágrafo comum às duas rotas: `Nas duas rotas, cada chamada recebe também as justificativas das candidatas já aceitas na rodada, para que o modelo não repita ideias.`

### B-23 · 4.4 Features · linha 886
- **Trecho:** `propôs três instruções alternativas e seis conjuntos de até quatro exemplos a serem avaliados`
- **Código:** `dspy.MIPROv2(metric=metrica, auto="light")`; no DSPy 3.2.1, `light` dá 3 instruções, 6 conjuntos e 10 tentativas (`mipro_optimizer_v2.py:48,282-289,314-315`). A instrução 0 é a original do projeto (linha 502), então foram duas novas. Com 4 contextos no conjunto de treino, cada conjunto teve no máximo 1 exemplo.
- **Troca:** `avaliou três instruções (a original e duas propostas por ele) e seis conjuntos de exemplos, de até quatro exemplos cada pelo limite da biblioteca e de no máximo um na prática`

### B-24 · 4.4 Features · linhas 888, 933
- **Trecho:** `a variação mensal da atenção ao código de negociação` · `mostra o total de \textit{features} geradas e selecionadas por tipo`
- **Código:** a variação é percentual (`baseline.py:74-77`). A linha "Geradas" da tab:composicao-pool soma as 120 aceitas, não as 138 tentativas (`analises/features_pool/rodar.py:50-51`).
- **Troca:** substitua `a variação mensal da atenção ao código de negociação` por `a variação percentual mensal da atenção ao código de negociação`; substitua `mostra o total de \textit{features} geradas e selecionadas por tipo` por `mostra o total de candidatas aceitas e selecionadas por tipo` (e, na tabela, `Geradas` por `Aceitas`)

### B-25 · 4.4 Features · linha 890
- **Trecho:** `só entram no ranking as candidatas que usam o Trends por meio de variações ou de padronizações calculadas sobre a própria série` · `A regra foi adotada depois das rodadas de geração e aplicada apenas na escolha das selecionadas.`
- **Código:** o critério é numérico (`validation.py:117-157`): a candidata é rodada com cada série do Trends multiplicada por uma constante, em três reescalas, e precisa manter Spearman ≥ 0,9999. Nas rodadas oficiais a regra só entrou na escolha; no código atual ela está dentro da validação (`validation.py:181`) e também trocou a 5ª feature da Baseline.
- **Troca:** substitua o primeiro trecho por `só entram no ranking as candidatas cujo valor normalizado não muda quando cada série do Trends é multiplicada por uma constante arbitrária, o que ocorre quando o Trends entra por meio de variações ou de padronizações calculadas sobre a própria série`; substitua o segundo por `A regra foi adotada depois das rodadas de geração e, nelas, aplicada apenas na escolha das selecionadas e na \textit{Baseline}; desde então, faz parte da validação automática.`

### B-26 · 4.4 e 5.2.1 Features (sem arquivo de origem) · linhas 890, 1312
- **Trecho:** `Das 120 candidatas aceitas, 84 a satisfazem (38 da rota \textit{Structured} e 46 da DSPy)` · `O valor médio foi de 0,23 na rota \textit{Structured} e de 0,15 na DSPy.`
- **Arquivo:** nenhum script ou saída do repositório guarda 84/38/46 nem 0,23/0,15. Refeitos em memória, batem (38 + 46; 0,2322 e 0,1495). O que está arquivado para a variabilidade é 0,24 e 0,13, com outro recorte (`mega_brain/candidates/consolidacao_v3.md:24,44`).
- **Troca:** nenhuma de número. Gravar a conta num script de `analises/` para fechar a fonte.

### B-27 · 4.4 Features · linha 892
- **Trecho:** `subtrai do valor de cada ativo a média das observações do mês e divide o resultado pelo desvio-padrão também daquele mês`
- **Código:** `mega_brain/contract.py:39-42`: média e desvio só dos membros do índice no mês (desvio amostral).
- **Troca:** `subtrai do valor de cada ativo a média dos ativos que compõem o índice no mês e divide o resultado pelo desvio-padrão desses mesmos ativos`

### B-28 · 4.4 Features · linha 929
- **Trecho:** `em que $r_{i,t+1}$ é o retorno do ativo $i$ entre $t$ e $t+1$`
- **Código:** `mega_brain/scoring.py:64` usa o retorno em excesso ao Ibovespa. Como os pesos somam zero, o resultado é o mesmo (diferença máxima de 2e-15 no recálculo).
- **Troca:** `em que $r_{i,t+1}$ é o retorno do ativo $i$ entre $t$ e $t+1$, medido em excesso ao Ibovespa (como os pesos somam zero, o resultado é o mesmo com o retorno bruto)`

### B-29 · 4.4 Features (quadro:exemplo-por-abordagem) · linha 963
- **Trecho:** `Quando a atenção macro ao dólar dispara acima`
- **Arquivo:** `manifest_v3.jsonl`, id 78: "Quando a atenção macro ao dólar (trends_macro_dolar) dispara acima...". A supressão do parêntese não está marcada.
- **Troca:** `Quando a atenção macro ao dólar [...] dispara acima`

### B-30 · 4.4 Features · linha 979
- **Trecho:** `A anonimização dos nomes das empresas e datas é motivada por esse risco`
- **Arquivo:** nenhum dado é enviado, mas a base de conhecimento cita PETR4 e Petrobras como exemplo, o universo e o período do painel (`analises/prompts_apendice/A_base_de_conhecimento.md:11,16-17,31,150`).
- **Troca:** `O não envio de dados, de nomes de empresas e de datas de eventos ao modelo é motivado por esse risco (a base de conhecimento informa apenas o universo, o período do painel e um ticker de exemplo)`

### B-31 · 4.5 Previsão · linha 987
- **Trecho:** `padronizado entre os ativos do mesmo mês`
- **Código:** `modelagem/orquestracao.py:26-32`: a padronização é feita só no treino e só com as linhas de treino de cada modelo (membros do índice com features completas; nas redes, com 12 meses completos). No IC o alvo não é padronizado.
- **Troca:** `padronizado, no treino, entre os ativos do mesmo mês que são membros do índice e têm \textit{features} completas`

### B-32 · 4.5 Previsão · linha 994
- **Trecho:** `fica na mesma escala dos \textit{scores} da regra de Grinold e Kahn (2000)`
- **Código:** `alocacao/views.py:55-61` repadroniza a previsão entre os ativos com view antes de aplicar a regra.
- **Troca:** `é novamente padronizada entre os ativos do mês para servir de \textit{score} na regra de Grinold e Kahn (2000)`

### B-33 · 4.5 Previsão · linha 1000
- **Trecho:** `que começa em 2010 e adiciona um ano a cada novo ciclo`
- **Dados:** o painel começa em jan/2010, mas a primeira linha completa é de jan/2011 nas árvores e a primeira sequência das redes é de dez/2011 (`analises/early_stopping/resultado.csv`).
- **Troca:** `cujo painel começa em 2010 (a primeira observação completa é de janeiro de 2011 nas árvores e de dezembro de 2011 nas redes) e que adiciona um ano a cada novo ciclo`

### B-34 · 4.5 Previsão · linha 1000
- **Trecho:** `e observações que seguem incompleta são descartadas`
- **Código e dados:** o descarte (`modelagem/dados.py:79`, `sequencias.py:48-49`) elimina 9% dos ativos-mês com alvo na Baseline e 39% na Structured, na DSPy e na Combined (recálculo em memória). O corte efetivo na validação é de 41 a 45 ativos por mês nessas três, contra 66 na Baseline.
- **Troca:** `e observações que seguem incompletas são descartadas, o que elimina 9\% dos ativos-mês com alvo na \textit{Baseline} e 39\% nas demais configurações`

### B-35 · 4.5 Previsão (sem arquivo de origem) · linha 1000
- **Trecho:** `o que reduz a sua amostra em 10 a 15\% no treino e em 2 a 5\% na avaliação`
- **Dados:** não há arquivo com esses percentuais. No recálculo, valem para os blocos de 2022 a 2026 das três configurações de LLM (Baseline: 7 a 10% no treino); na validação a redução é de 11 a 25% no treino e de 2 a 9% no teste.
- **Troca:** `o que reduz a sua amostra em 7 a 15\% no treino e em 2 a 5\% no teste dos blocos da avaliação (2022 a 2026), e em 11 a 25\% no treino e em 2 a 9\% no teste dos blocos da validação (2016 a 2021)`

### B-36 · 4.5 Previsão · linha 1002
- **Trecho:** `Nas árvores, a complexidade é controlada apenas pela grade de hiperparâmetros`
- **Código:** fora da grade, o XGBoost tem `subsample=0.8`, `colsample_bytree=0.8` e `reg_lambda=1.0` fixos (`modelagem/arvores.py:42-44`). As redes usam Adam, sem dropout nem decaimento de pesos (`recorrentes.py:64-70`); o texto não cita o otimizador.
- **Troca:** `Nas árvores não há \textit{early stopping}, e a complexidade é controlada pela grade de hiperparâmetros e, no XGBoost, por valores fixos de amostragem de linhas e de colunas (0,8) e de regularização L2 (1,0). As redes usam o otimizador Adam, sem \textit{dropout} e sem decaimento de pesos`

### B-37 · 4.5 Previsão · linha 1004
- **Trecho:** `Na validação, as previsões da GRU feitas com sementes distintas tinham correlação de 0,01 entre si`
- **Arquivo:** `analises/estabilidade_modelos/resultado.md`: os três valores (0,01; 0,91; 0,74) são da configuração Combined da v5, com 11 sementes.
- **Troca:** `Na validação da configuração \textit{Combined} dessa versão, as previsões da GRU feitas com 11 sementes distintas tinham correlação média de 0,01 entre si`

### B-38 · 4.6 Regimes · linha 1056
- **Trecho:** `Também não houve uma seleção prévia entre as séries, já que`
- **Código:** `regime/dados.py:13-15` registra a escolha do conjunto ("Enxuto anti-colinear"). Uma nona série e K = 3 foram testados e rejeitados depois de comparados também em 2022–2024 (`regime/resultados/experimento_cientista.md`).
- **Troca:** `As oito séries foram definidas pelo pesquisador, sem seleção estatística entre elas, já que`

### B-39 · 4.6 Regimes (quadro:entradas-sjm) · linha 1071
- **Trecho:** `CDI & Variação mensal &`
- **Código:** `regime/dados.py:89`: primeira diferença, em pontos percentuais, da taxa acumulada no mês. Como o mês tem de 18 a 23 dias úteis, 78% da variância da série vem do calendário (recálculo em memória). Com uma série neutra de calendário os regimes ficam idênticos.
- **Troca:** `CDI & Diferença mensal da taxa acumulada no mês (p.p.) &`

### B-40 · 4.6 Regimes · linhas 1086, 1090
- **Trecho:** `Inconclusiva indica que os dois testes discordam.` · `e inconclusiva quando os dois testes discordam`
- **Código:** `analises/adf_kpss/rodar.py:43-44`: "inconclusiva" cobre os dois casos em que as conclusões são opostas (ambos rejeitam ou nenhum rejeita). No ΔCDI nenhum rejeita, e "discordam" fica ambíguo ao lado de "nenhum dos dois rejeita".
- **Troca:** substitua `Inconclusiva indica que os dois testes discordam.` por `Inconclusiva indica que os dois testes apontam conclusões opostas, o que ocorre quando ambos rejeitam ou nenhum rejeita a sua hipótese nula.`; substitua `e inconclusiva quando os dois testes discordam` por `e inconclusiva quando os dois apontam conclusões opostas (ambos rejeitam ou nenhum rejeita)`

### B-41 · 4.6 Regimes · linha 1090
- **Trecho:** `O CDI também não é estacionário em nível em nenhuma das especificações`
- **Arquivo:** `analises/adf_kpss/resultado.md`: CDI em nível com constante é "inconclusiva" (ADF p = 0,045), e "não estacionária" só com tendência.
- **Troca:** `O CDI também não é classificado como estacionário em nível em nenhuma das especificações`

### B-42 · 4.6 Regimes (sem fonte v6) · linha 1090
- **Trecho:** `o modelo não classificava a pandemia de Covid-19 como estresse, porque a tendência das próprias variáveis fazia as trocas de regime acompanharem as suas quebras estruturais`
- **Arquivo:** não há resultado salvo. No recálculo com os dados da v6 e as três séries em nível, o modelo faz uma única troca, em fev/2018, e a pandemia fica dentro do bloco que receberia o nome de estresse.
- **Troca:** `o modelo não isolava a pandemia de Covid-19 como um episódio de estresse, porque fazia uma única troca de estado no treino, no início de 2018, acompanhando a quebra estrutural das próprias variáveis`

### B-43 · 4.6 Regimes · linha 1092
- **Trecho:** `$\kappa^2 \in \{2, 3, 4, 6, 8\}$. Como o agrupamento`
- **Código:** a biblioteca divide o λ pela raiz do número de entradas antes de usá-lo (`jumpmodels/sparse_jump.py:306`); no artefato, `jump_penalty = 1,7678 = 5/√8`. Quem implementar a Equação do texto com λ = 5 não reproduz o modelo.
- **Troca:** `$\kappa^2 \in \{2, 3, 4, 6, 8\}$. Os valores de $\lambda$ são os do parâmetro da biblioteca, que o divide pela raiz do número de entradas ($\sqrt{8}$) antes de aplicá-lo na função objetivo. Como o agrupamento`

### B-44 · 4.6 Regimes · linha 1092
- **Trecho:** `e a escolha segue três passos (Figura~\ref{fig:funil-decisao-sjm}).`
- **Código:** só o filtro 1 está em código (`regime/sjm.py:111-113`). λ = 5 e κ² = 4 são constantes fixadas à mão (`regime/executar.py:20-25`), escolhidas na grade de uma versão anterior. Na grade da v6 o funil leva ao mesmo resultado.
- **Troca:** `e a escolha, feita por inspeção do pesquisador, segue três passos (Figura~\ref{fig:funil-decisao-sjm}).`

### B-45 · 4.6 e 5.2.3 Regimes (sem arquivo de origem) · linha 1121
- **Trecho:** `e a pandemia de Covid-19, de fevereiro de 2020 a fevereiro de 2021,`
- **Arquivo:** as colunas "2011", "Covid" e "2012 a 2019" da tab:grade-sjm e o estresse na avaliação de λ = 0, 20 e 50 não saem de nenhum script; todas as células batem no recálculo em memória. A janela da Covid coincide exatamente com o bloco que o próprio modelo produz com λ = 5 e λ = 10.
- **Troca:** `e a pandemia de Covid-19, de fevereiro de 2020 a fevereiro de 2021, janela que coincide com o bloco identificado pelos próprios modelos,` (e gerar as colunas em `analises/regime_descricao/rodar.py`)

### B-46 · 4.6 Regimes · linha 1123
- **Trecho:** `entra e sai do estresse com algum atraso em relação ao rótulo do ajuste`
- **Dados:** a entrada coincide em 2 dos 3 episódios do treino; a saída atrasa nos três (3, 1 e 1 mês).
- **Troca:** `sai do estresse com algum atraso em relação ao rótulo do ajuste e, em um dos três episódios do treino, também entra um mês depois`

### B-47 · 4.7 Alocação · linha 1156
- **Trecho:** `calculado com os retornos padronizados dos últimos 60 meses`
- **Código:** `alocacao/covariancia.py:81`: só os ativos sem retorno faltante nos 60 meses (64 a 75 dos 79 a 87 investíveis).
- **Troca:** `calculado com os retornos padronizados dos últimos 60 meses dos ativos com histórico completo nessa janela (de 64 a 75 por mês)`

### B-48 · 4.7 Alocação · linha 1156
- **Trecho:** `o que pode gerar correlações incompatíveis entre si`
- **Código:** a projeção (`covariancia.py:106-121`) é de fato o método espectral de Rebonato e Jäckel: autovalores abaixo do piso sobem para o piso e a diagonal é reescalada para 1. Não é Higham nem corte simples. Foi acionada nos 53 meses, com 11 a 18 autovalores abaixo do piso (1e-4, não zero).
- **Troca:** `o que gerou, nos 53 meses da avaliação, correlações incompatíveis entre si (de 11 a 18 autovalores negativos)`

### B-49 · 4.7 Alocação · linha 1158
- **Trecho:** `dada pela razão entre o seu prêmio médio sobre o CDI e a sua variância`
- **Código:** `covariancia.py:160-165`: o prêmio usa os meses desde jan/2010; a variância usa o retorno do Ibovespa desde fev/2008. Sem efeito na carteira (a contingência entra nos 53 meses).
- **Troca:** `dada pela razão entre o seu prêmio médio sobre o CDI, desde 2010, e a variância dos seus retornos mensais, desde 2008, ambos até o mês anterior à decisão`

### B-50 · 4.7 Alocação · linha 1158
- **Trecho:** `o seu valor não altera a carteira sem \textit{views} no regime calmo`
- **Código:** sem views o objetivo é δ·[w'Σw_mkt − (g/2)·w'Σw]; δ sai em evidência com qualquer g. Em set/2022 (estresse), trocar δ de 2,5 para 1,0 ou 5,0 muda os pesos em no máximo 5e-16.
- **Troca:** `o seu valor não altera a carteira sem \textit{views}`

### B-51 · 4.7 Alocação · linha 1202
- **Trecho:** `Sem \textit{views} e sem restrições ativas, a solução é exatamente $w_t^{mkt}$`
- **Código:** `alocacao/backtest.py:85`: com g = 2 a solução sem views é a mistura da Equação eq:mistura-regime.
- **Troca:** `Sem \textit{views}, sem restrições ativas e no regime calmo, a solução é exatamente $w_t^{mkt}$`

### B-52 · 5.1 Avaliação operacional · linha 1240
- **Trecho:** `A pipeline foi executada de forma integral, a partir dos pontos de entrada disponibilizados (subseção~\ref{sec:execucao}), e a duração de cada etapa foi medida.`
- **Arquivo:** pela CLI foram medidos `update-data`, `train`, `regime`, `backtest` e `allocate` (`analises/tempos_etapas/cli.jsonl`). Seleção e ablações vêm do registro das execuções de 22/11.
- **Troca:** `Os comandos do ciclo de decisão foram executados em sequência, a partir dos pontos de entrada disponibilizados (subseção~\ref{sec:execucao}), e a duração de cada um foi medida; os tempos da seleção de modelos e das ablações vêm do registro das execuções oficiais.`

### B-53 · 5.1 Avaliação operacional · linha 1272
- **Trecho:** `todos os comandos da linha de comando executados em sequência, da atualização dos dados à carteira do mês, levam 3,9 minutos`
- **Arquivo:** 18,8 + 117,5 + 7,9 + 76,5 + 11,2 = 231,9 s. A importação da Economatica e os comandos de pesquisa não entram.
- **Troca:** `os comandos \texttt{update-data} (séries macroeconômicas, VIX e fatores), \texttt{train}, \texttt{regime}, \texttt{backtest} e \texttt{allocate}, executados em sequência, levam 3,9 minutos`

### B-54 · 5.2.1 Features · linha 1310
- **Trecho:** `foram definidas antes de qualquer dado`
- **Código:** a 5ª feature foi trocada em 21/11/2026, depois das rodadas (`baseline.py:68`), e os cortes de extremos olharam a distribuição dos dados (`baseline.py:57-58`). O que o código sustenta é que nenhuma foi escolhida pelo desempenho.
- **Troca:** `foram definidas sem consulta ao desempenho na janela de descoberta`

### B-55 · 5.2.1 Features · linha 1310
- **Trecho:** `tinham, entre 2010 e 2018, sinal médio oposto ao da descoberta`
- **Código:** `analises/estabilidade_modelos/causa_raiz.py:111` usa a média simples de dois subperíodos (2010–2015 e 2016–2018), e dá 13. Pela média dos meses de 2010 a 2018 seriam 12.
- **Troca:** `tinham, na média dos subperíodos 2010 a 2015 e 2016 a 2018, IC de sinal oposto ao da descoberta`

### B-56 · 5.2.2 Previsões · linha 1350
- **Trecho:** `o que equivale a entre 18 e 172 atualizações dos pesos, número que cresce ao longo da validação porque o histórico de treino aumenta conforme a janela é expandida`
- **Arquivo:** `analises/early_stopping/resultado.md`: 18 a 172 é a faixa das medianas por bloco; entre sementes vai de 12 a 344. Na Structured cai de 24 para 18 de 2016 para 2017, e o salto de 2021 vem da época escolhida.
- **Troca:** `o que equivale, na mediana de cada bloco anual, a entre 18 e 172 atualizações dos pesos (de 12 a 344 entre sementes), número que tende a crescer ao longo da validação porque o histórico de treino aumenta`

### B-57 · 5.2.2 Previsões · linha 1352
- **Trecho:** `(t = 3,27; p = 0,001), o único IC positivo significativo`
- **Código:** o p vem da distribuição normal, sem correção de pequenas amostras (`modelagem/avaliacao.py:56-57`); pela t de Student com 16 graus de liberdade seria 0,005. O t sem a correção de Newey-West é 1,93 (recálculo com os modelos salvos).
- **Troca:** `(t = 3,27; p = 0,001 pela distribuição normal; o t sem a correção de Newey-West é 1,93), o único IC positivo significativo`

### B-58 · 5.2.3 Regimes · linha 1386
- **Trecho:** `de maior separação entre as combinações com persistência suficiente`
- **Arquivo:** `regime/resultados_v2/grid_search.csv`: λ = 1 com κ² = 2 é válida (persistência 3,3) e tem separação 0,154, acima de 0,130. A frase vale só entre as linhas da tabela (κ² = 4).
- **Troca:** `de maior separação entre as linhas da tabela com persistência suficiente`

### B-59 · 5.2.3 Regimes · linha 1388
- **Trecho:** `Retirar essa série do modelo não altera o regime de nenhum mês.`
- **Arquivo:** vale para o rótulo do ajuste e para o online da avaliação (`analises/ablacao/resultados/regime_sem_crise.json`). O online do treino muda em 2 meses (jan/2012 e ago/2015), por recálculo em memória.
- **Troca:** `Retirar essa série do modelo não altera o rótulo do ajuste em nenhum mês do treino nem o rótulo \textit{online} em nenhum mês da avaliação.`

### B-60 · 5.2.3 e 5.2.6 Regimes · linha 1390
- **Trecho:** `estão todos em 2022, o que faz do período um único episódio`
- **Arquivo:** `regime/resultados_v2/regime_final.json`: fev/2022 e abr–dez/2022; março é calmo. A mesma ideia reaparece em `de modo que esses resultados se referem a um único episódio`.
- **Troca:** `estão todos em 2022, em fevereiro e de abril a dezembro, o que faz do período praticamente um único episódio`

### B-61 · 5.2.3 Regimes · linha 1414
- **Trecho:** `enquanto o período de recessão doméstica entre 2015 e 2016 é ignorado`
- **Dados:** o rótulo online, que é o da figura citada, marca ago–set/2015.
- **Troca:** `enquanto o período de recessão doméstica entre 2015 e 2016 fica quase todo no estado calmo, com apenas agosto e setembro de 2015 em estresse`

### B-62 · 5.2.4 Carteiras · linha 1426
- **Trecho:** `São analisadas métricas de risco e retorno, de janeiro de 2022 a maio de 2026, líquidas de custos.`
- **Código:** jan/2022 a mai/2026 são os 53 meses de formação; os retornos vão de fev/2022 a jun/2026. O CDI de 70,8% é o desses meses (`analises/carteiras/tabela_principal.py:65-68`); pelo período escrito daria 70,2%. Vale também para as legendas das tabelas.
- **Troca:** `São analisadas métricas de risco e retorno das carteiras formadas de janeiro de 2022 a maio de 2026, cujos retornos vão de fevereiro de 2022 a junho de 2026, líquidas de custos.`

### B-63 · 5.2.4 Carteiras · linha 1426
- **Trecho:** `O Sharpe é calculado sobre o retorno em excesso ao CDI, que acumulou`
- **Código:** `alocacao/backtest.py:171-174`: média do excesso dividida pelo desvio do retorno (não do excesso), vezes √12. A diferença fica na quarta casa.
- **Troca:** `O Sharpe é a média mensal do retorno em excesso ao CDI dividida pelo desvio-padrão do retorno, anualizada por $\sqrt{12}$. O CDI acumulou`

### B-64 · 5.2.4 Carteiras · linha 1465
- **Trecho:** `inclinação que a \textit{Combined} acentua`
- **Arquivo:** `analises/setores/tabelas/setores_medios.md`: em mineração a Combined tem 12,0%, a referência 11,8% e o Ibovespa 14,0%. Nos outros quatro setores a frase vale.
- **Troca:** `inclinação que a \textit{Combined} acentua, exceto em mineração`

### B-65 · 5.2.5 Atenção · linha 1477
- **Trecho:** `são trocadas entre os ativos dentro de cada mês, e as três séries de um ativo passam juntas para outro`
- **Código:** `analises/ablacao/permutacao.py:22-25`: sorteio novo a cada mês, entre todas as ações do painel com as três séries (167 na avaliação), não só entre os membros do índice.
- **Troca:** `são trocadas, com sorteio novo a cada mês, entre todas as ações do painel com dados de busca, e os três valores de um ativo no mês passam juntos para outro`

### B-66 · 5.2.5 Atenção · linha 1503
- **Trecho:** `O resultado é um entre doze testes`
- **Código:** `analises/ablacao/resumo.py:27-34`: seis métricas em duas versões. A tabela mostra quatro métricas e o parágrafo cita uma quinta; o acumulado bruto não aparece. Quem contar pelo texto chega a dez.
- **Troca:** `O resultado é um entre doze testes (seis métricas, incluindo o retorno acumulado bruto e o IC do subperíodo, em duas versões)`

### B-67 · 5.2.5 Atenção (fonte não commitada) · linha 1490
- **Trecho:** `$-$17,2\% $\pm$ 1,2\%`
- **Arquivo:** a coluna de drawdown líquido da tab:ablacao só existe nos arquivos modificados e não commitados de `analises/ablacao/resultados/` (campo `max_drawdown_liquido`, acrescentado em 26/11). Na versão commitada o drawdown era o bruto (−18,1%; p = 0,92). Não há script nem log que mostre como o campo foi preenchido nas 200 sementes.
- **Troca:** nenhuma no texto. Commitar a pasta e registrar como o campo foi gerado.

### B-68 · 5.2.6 Impacto do regime · linha 1533
- **Trecho:** `com 16,3\% do índice`
- **Arquivo:** a coluna do estudo de caso é a carteira de referência renormalizada (`analises/estudo_caso/rodar.py:36`). No índice, a VALE3 pesa 15,8% e a VIVT3, 0,84%.
- **Troca:** substitua `com 16,3\% do índice` por `com 16,3\% da carteira de referência`; substitua `que pesa 0,9\% no Ibovespa` por `que pesa 0,9\% na carteira de referência`; substitua `contra 0,3\% e 0,5\% no índice` por `contra 0,3\% e 0,5\% na referência`

### B-69 · 5.2.6 Impacto do regime · linha 1533
- **Trecho:** `já que o fator também reduz a confiança nas \textit{views}`
- **Código:** refazendo set/2022 com o fator em um canal por vez, a distância entre a Combined e a carteira sem views é 0,305 só em Ω, 0,188 só em δ e 0,115 nos dois (recálculo em memória). O canal que mais encolhe o efeito das views é o da aversão ao risco.
- **Troca:** `já que o fator reduz a confiança nas \textit{views} e, ao dobrar a aversão ao risco, também reduz o desvio que elas produzem`

### B-70 · 5.2.7 Atribuição · linha 1567
- **Trecho:** `os custos do giro respondem por cerca de 0,12 ponto percentual ao mês`
- **Arquivo:** 0,12 é a diferença entre os α ativos líquido e bruto, isto é, o custo a mais que a referência. O custo total da Combined é 0,156 ponto ao mês.
- **Troca:** `os custos do giro adicional em relação ao BL sem \textit{views} respondem por cerca de 0,12 ponto percentual ao mês`

### B-71 · 5.2.7 Atribuição · linha 1569
- **Trecho:** `e os $\alpha$ seguem não significativos`
- **Arquivo:** vale para o retorno total. O α ativo líquido da Combined continua significativo no modelo estendido (−0,30% ao mês; t = −2,19).
- **Troca:** `os $\alpha$ do retorno total seguem não significativos e o $\alpha$ ativo líquido da \textit{Combined} se mantém ($-$0,30\% ao mês; t = $-$2,19)`

---

### 2.3 Gravidade C (contradição interna ou referência cruzada)

### C-01 · 1.3 Estrutura do Trabalho · linhas 468, 470
- **Trecho:** `Além da seção atual, o trabalho conta com mais seis seções.` · `O trabalho ainda conta com a conclusão do trabalho e os anexos, que correspondem`
- **Texto:** o documento tem seis seções numeradas, então são mais cinco. Os complementos são citados no corpo como "Apêndice A" e "Apêndice B", não como anexos.
- **Troca:** substitua `mais seis seções` por `mais cinco seções`; substitua `e os anexos, que correspondem` por `e os apêndices, que correspondem`

### C-02 · 1 Introdução · linha 437
- **Trecho:** `por meio de ablações que removem ou embaralham os sinais do Google Trends`
- **Texto e código:** nas features só houve embaralhamento. Existe uma remoção, mas no modelo de regimes: a série de atenção a crise foi retirada (`analises/ablacao/regime.py`), resultado citado em 5.2.3 e 5.2.5.
- **Troca:** `por meio de ablações que embaralham os sinais do Google Trends nas \textit{features} e removem a série de atenção do modelo de regimes`

### C-03 · remissões escritas à mão · linhas 483, 779, 1239, 1276, 1283, 1390, 1503
- **Trecho:** `como detalhado em seções posteriores` · `apontadas na introdução` · `Como definido nos objetivos deste trabalho` · `descrita na mesma subseção, completa` · `As subseções seguintes tratam dos resultados obtidos em cada etapa da esteira.` · `diferentemente do Sharpe das carteiras apresentado posteriormente` · `efeito retomado na análise do regime sobre as carteiras` · `como mostrado na análise dos regimes`
- **Trocas (labels a criar entre parênteses):**
  - substitua `como detalhado em seções posteriores` por `como detalhado na seção~\ref{sec:desenvolvimento}` (criar `\label{sec:desenvolvimento}` depois de `\section{Desenvolvimento da Solução}`)
  - substitua `apontadas na introdução` por `apontadas na seção~\ref{sec:introducao}` (criar `\label{sec:introducao}` depois de `\section{INTRODUÇÃO}`)
  - substitua `Como definido nos objetivos deste trabalho` por `Como definido nos objetivos deste trabalho (subseção~\ref{sec:objetivos})` (criar `\label{sec:objetivos}` depois de `\subsection{Objetivos}`)
  - substitua `descrita na mesma subseção, completa` por `descrita na subseção~\ref{sec:reprodutibilidade}, completa` ("mesma subseção" lê-se como a 5.1, mas a reprodução está na 3.6)
  - substitua `As subseções seguintes tratam dos resultados obtidos em cada etapa da esteira.` por `A subseção~\ref{sec:desempenho-esteira} trata dos resultados obtidos em cada etapa da esteira.`
  - substitua `diferentemente do Sharpe das carteiras apresentado posteriormente` por `diferentemente do Sharpe das carteiras (Tabela~\ref{tab:carteiras})`
  - substitua `efeito retomado na análise do regime sobre as carteiras` por `efeito retomado na subseção~\ref{sec:efeito-regime}`
  - substitua `como mostrado na análise dos regimes` por `como mostrado na subseção~\ref{sec:avaliacao-regimes}` (criar `\label{sec:avaliacao-regimes}` depois de `\subsubsection{Regimes}`)
- **Também à mão, sem troca obrigatória:** `ou altera as conclusões das subseções anteriores`; "primeiro", "segundo", "terceiro", "quarto" e "quinto objetivo específico" (a ordem confere com a lista da seção 1.1.2; para automatizar, pôr `\label{obj:1}` a `\label{obj:5}` nos itens da lista). A remissão `(como as citadas na seção 4.5)` está em A-13.

### C-04 · `\ref` sem o tipo · linha 1234
- **Trecho:** `A avaliação operacional (\ref{sec:avaliacao-operacional})` · `o desempenho da esteira (\ref{sec:desempenho-esteira})` · `como a de sensibilidade (\ref{sec:sensibilidade})`
- **Troca:** `(subseção~\ref{sec:avaliacao-operacional})`, `(subseção~\ref{sec:desempenho-esteira})` e `(subseção~\ref{sec:sensibilidade})` nos três parênteses

### C-05 · seção e subseção trocadas, e grafia do tipo · linhas 483, 708, 1010
- **Trecho:** `como ocorre na seção~\ref{sec:features}` · `O quadro \ref{quadro:bibliotecas-python}` · `sintetizadas pela figura~\ref{fig:etapas}`
- **Texto:** `sec:features` é subseção (4.4). Os outros dois fogem do padrão "Quadro~" e "Figura~" usado no resto do texto.
- **Troca:** substitua `como ocorre na seção~\ref{sec:features}` por `como ocorre na subseção~\ref{sec:features}`; substitua `O quadro \ref{quadro:bibliotecas-python}` por `O Quadro~\ref{quadro:bibliotecas-python}`; substitua `sintetizadas pela figura~\ref{fig:etapas}` por `sintetizadas pela Figura~\ref{fig:etapas}`
- **Só registro:** `sec:sensibilidade` (5.2.8), `sec:efeito-regime` (5.2.6) e `sec:atribuicao` (5.2.7) são de terceiro nível e são chamadas de "subseção" em cinco lugares. As demais remissões usam o nível certo.

### C-06 · elementos citados que não existem · linhas 572, 1004
- **Trecho:** `estão no Apêndice~A.` · `são reportados no Apêndice~B.`
- **Texto:** o Apêndice A é citado duas vezes (seções 2.4 e 4.4) e o B uma vez (4.5). Nenhum existe ainda. O material do A já está em `analises/prompts_apendice/`; o B (resultados das versões anteriores) teria como base `alocacao/resultados/versoes/`.
- **Troca:** criar os apêndices com `\label{ap:prompts}` e `\label{ap:versoes}` e trocar `Apêndice~A` por `Apêndice~\ref{ap:prompts}` e `Apêndice~B` por `Apêndice~\ref{ap:versoes}`.

### C-07 · labels nunca citados · linhas 693, 1471
- **Trecho:** `\label{fig:dashboard}` · `\label{fig:retorno-acumulado}`
- **Lista completa (12):** `fig:dashboard`, `fig:retorno-acumulado`, `eq:ic-spearman`, `eq:peso-feature-dolar-neutro`, `eq:retorno-carteira-feature`, `eq:sharpe-carteira-feature`, `eq:alvo-padronizado`, `eq:objetivo-jump-model`, `eq:views-gk`, `eq:omega`, `eq:posterior-bl`, `eq:otimizacao`. As dez equações são introduzidas por dois-pontos no próprio parágrafo; as duas figuras não são mencionadas em lugar nenhum.
- **Troca:** substitua `A principal, voltada à exposição dos resultados, reúne` por `A principal (Figura~\ref{fig:dashboard}), voltada à exposição dos resultados, reúne`; substitua `é reportado pela Tabela~\ref{tab:carteiras}, ao lado` por `é reportado pela Tabela~\ref{tab:carteiras} e pela Figura~\ref{fig:retorno-acumulado}, ao lado`

### C-08 · citações autor-ano × lista de referências · linha 429
- **Trecho:** `(JOHNSON, 2018 apud MCELHANEY, 2018)`
- **Resultado:** conferidas todas as citações do corpo contra a lista. Além dos dois casos já conhecidos (JOHNSON só como apud; REY, 2013 na lista sem citação), não há citação sem entrada, entrada sem citação, nem divergência de ano ou de grafia. `Aydınhan` (com ı sem ponto) no texto corresponde a `AYDINHAN` na lista. Só registro, fora do escopo: a lista não está em ordem alfabética.

### C-09 · o mesmo dado com valores ou classificações diferentes · linhas 653, 1121
- **Trecho:** `Decisão & \texttt{train} e \texttt{regime}` · `A grade completa, os pesos estimados e a classificação dos episódios por combinação estão na seção~\ref{sec:avaliacao}.`
- **Texto:**
  - `train` e `regime` aparecem no ciclo de pesquisa no texto e na fig:ciclos ("Treino e seleção de modelos"), como "Decisão" no quadro:comandos e como "Anual" e "Uma vez" na tab:tempos. No código, `train` é dos dois ciclos (`adda/__main__.py:1-5`). O quadro também omite o comando `dashboard` (`adda/__main__.py:136-140`).
  - A seção 4.6 promete "a grade completa" e "por combinação"; a tab:grade-sjm traz só as 7 linhas de κ² = 4, das 35 combinações.
  - Número de ativos por mês: "70 a 90" (4.5), "mediana de 70" (4.3) e "79 a 87" (4.7). Ver A-09.
  - Início dos fatores: "2010-02" no quadro e "mar/2010" na legenda e no treino do regime. Ver A-17.
- **Troca:** substitua `Decisão & \texttt{train} e \texttt{regime}` por `Pesquisa e decisão & \texttt{train} e \texttt{regime}`; substitua `A grade completa, os pesos estimados e a classificação dos episódios por combinação estão na seção~\ref{sec:avaliacao}.` por `A grade de $\lambda$ (com $\kappa^2 = 4$), os pesos estimados e a classificação dos episódios por valor de $\lambda$ estão na seção~\ref{sec:avaliacao}.`

### C-10 · símbolo com dois significados: z · linhas 1163, 1167
- **Trecho:** `Q_{i,t} = \Pi_{i,t} + IC \cdot \sigma_{i,t} \cdot z_{i,t},` · `em que $z_{i,t}$ é a previsão $\hat{y}_{i,t+1}$ padronizada`
- **Texto:** na seção 4.4, $z_{i,t}$ é o valor padronizado da feature (texto e Equações eq:ic-spearman e eq:peso-feature-dolar-neutro). Na Equação eq:views-gk, é a previsão padronizada.
- **Troca:** substitua `Q_{i,t} = \Pi_{i,t} + IC \cdot \sigma_{i,t} \cdot z_{i,t},` por `Q_{i,t} = \Pi_{i,t} + IC \cdot \sigma_{i,t} \cdot \tilde{y}_{i,t},`; substitua `em que $z_{i,t}$ é a previsão $\hat{y}_{i,t+1}$ padronizada` por `em que $\tilde{y}_{i,t}$ é a previsão $\hat{y}_{i,t+1}$ padronizada`. A lista de símbolos já colada supõe essa troca.

### C-11 · símbolos com dois significados: t, σ, r e w · linha 920
- **Trecho:** `r_t = \sum_i w_{i,t} \cdot r_{i,t+1}`
- **Texto:**
  - `t` é o índice do mês nas equações e a estatística t nas tabelas e no texto ("t = 3,27"). Convenção comum; para separar, escrever "estatística $t$" sempre por extenso ou usar `$t_{NW}$`.
  - `\sigma(\cdot)` é o operador desvio-padrão em eq:sharpe-carteira-feature e eq:alvo-padronizado; `\sigma_{i,t}` é o desvio histórico do ativo em eq:views-gk.
  - `r_t` é o retorno da carteira simulada e `r_{i,t+1}` o do ativo, na mesma equação, com índices de tempo diferentes para o mesmo mês de retorno.
  - `w_{i,t}` é o peso da carteira dólar-neutra de uma feature (4.4) e `w_t`, `w_t^{*}`, `w_{i,t}^{*}` são os da carteira final (4.7).
- **Troca (opcional):** substitua `r_t = \sum_i w_{i,t} \cdot r_{i,t+1}` por `r^{p}_{t+1} = \sum_i w_{i,t} \cdot r_{i,t+1}` e use `r^{p}` também na equação do Sharpe.

### C-12 · a mesma coisa com notações diferentes · linhas 888, 1587
- **Trecho:** `Fator de regime ($g$) & 1,0` · `entre os fechamentos de t−12 e t−2`
- **Texto:**
  - Fator de regime: `$g_t$` nas equações e na tab:config-alocacao; `$g$` na tab:sensibilidade e na seção 5.2.8.
  - Índices de mês em texto puro com o sinal de menos Unicode (`t−12 e t−2`) na seção 4.4 e em modo matemático (`$t-12$`) no quadro.
  - IC: `\rho_t` na Equação eq:ic-spearman, "IC" no texto e `$IC$` (itálico, lê-se I·C) na eq:views-gk. Sugestão: `\mathrm{IC}` na equação.
  - `R²` com caractere Unicode nas tabelas e no texto, fora do modo matemático (`$R^2$`).
  - "Ibovespa", "Ibov" (4.7) e "IBOV" (fig:etapas) para o mesmo índice.
- **Troca:** uniformizar; nenhum caso muda conteúdo.

### C-13 · eq:sharpe-carteira-feature e eq:objetivo-jump-model · linha 925
- **Trecho:** `\text{Sharpe} = \frac{\overline{r_t}}{\sigma(r_t)} \cdot \sqrt{12}`
- **Texto:** a barra de média está sobre `r_t` com o índice (`\overline{r_t}`), enquanto a outra média do texto é `\bar{r}^e_{t+1}`. Na eq:objetivo-jump-model, `\Theta` e `\theta_k` são definidos, mas o índice `k` não aparece na equação (aparece `\theta_{s_t}`), e `T` não é definido no texto.
- **Troca (opcional):** `\text{Sharpe} = \frac{\bar{r}}{\sigma(r)} \cdot \sqrt{12}` e acrescentar "em que $T$ é o número de meses do treino" depois da Equação eq:objetivo-jump-model.

### C-14 · siglas usadas antes de definidas ou nunca definidas · linha 454
- **Trecho:** `a partir da comparação do IC de \textit{Spearman}`
- **Usadas antes da definição:**
  - IC: usada no objetivo específico 5 e na seção 2.4 ("soma do IC médio com o Sharpe"); definida só em 4.2 ("coeficiente de informação (IC)").
  - LSTM: usada em 2.3; expandida só em 4.5.
  - ADF e KPSS: no cabeçalho e na nota do quadro:entradas-sjm antes do parágrafo que os apresenta.
  - BAB: no quadro:fontes-dados (4.3); definida em 5.2.7.
  - WML: no quadro:entradas-sjm (4.6); definida em 5.2.7.
- **Nunca expandidas no texto:** GRU, ADF, KPSS, VIX, CBOE, CDI, IPCA, PTAX, Selic, B3, BCB e SGS (aparecem como "BCB (SGS)" no quadro), bps, IA, MIPROv2, OSQP, DSPy, NEFIN (o texto dá "Center for Research in Financial Economics", que não corresponde às letras; o nome é Núcleo de Pesquisa em Economia Financeira). RF só é explicada na nota da tab:ic-modelos; "Rf" de "Mkt−Rf" não é explicada.
- **Troca:** substitua `a partir da comparação do IC de \textit{Spearman}` por `a partir da comparação do coeficiente de informação (IC) de \textit{Spearman}`. As demais ficam cobertas pela lista de siglas (`listas.tex`); o mínimo no corpo é expandir GRU, ADF e KPSS na primeira ocorrência.

### C-15 · siglas definidas mais de uma vez · linha 572
- **Trecho:** `modelos de linguagem de grande porte (LLMs)`
- **Texto:**
  - LLMs: "grandes modelos de linguagem (LLMs)" (1.1.2), título da 2.4 e "modelos de linguagem de grande porte (LLMs)" (2.4).
  - SJM: "Sparse Jump Models (SJM)" (2.3), "sparse jump models (SJMs)" (4.2) e "Sparse Jump Model (SJM)" (4.6).
  - WML: "Fator momentum (WML)" (quadro, 4.6) e "fator momentum (WML) de Carhart" (5.2.7).
  - IC: definido em 4.2 e de novo, por extenso, depois de já usado (ver C-14).
- **Troca:** manter a definição só na primeira ocorrência; por exemplo, substitua `modelos de linguagem de grande porte (LLMs)` por `LLMs`.

### C-16 · afirmações da Introdução, dos Objetivos e das Justificativas × o que foi feito · linha 435
- **Trecho:** `cada etapa da esteira incorpora controles temporais verificados por testes automatizados`
- **Conferido e coerente:** período de comparação (jan/2022 a mai/2026), comparadores (Ibovespa, Markowitz, pesos iguais, BL sem views), entrega (CLI, relatório mensal, dashboard), os cinco objetivos específicos contra as subseções 5.1 e 5.2.1 a 5.2.8, e a justificativa de reportar variabilidade entre gerações, custo e controles.
- **Pontos a ajustar:**
  - "ablações que removem ou embaralham": ver C-02.
  - "mais seis seções" e "anexos": ver C-01.
  - "com base em código aberto": ver B-01.
  - "cada etapa ... controles temporais verificados por testes automatizados": há testes de informação futura para as features (`tests/mega_brain/test_validation.py`), para a alocação (`tests/alocacao/`) e para o regime online (`tests/regime/`); a etapa de dados (defasagens de balanço e do IPCA) é coberta por `tests/mega_brain/test_painel.py`. Coerente; nenhum teste cobre o risco de conhecimento prévio do modelo de linguagem, que o próprio texto trata como limitação.
- **Troca:** nenhuma além das já listadas.

### C-17 · compilação (por busca; não há TeX instalado) · linha 420
- **Trecho:** `\setcounter{page}{4}`
- **Achados por leitura do arquivo:**
  - Nenhum `\ref` indefinido e nenhum `\label` duplicado. Ambientes e chaves balanceados.
  - `\setcounter{page}{4}` antes da Introdução: com as listas, os pré-textuais passam de quatro páginas, então a numeração repete e o hyperref avisa "destination with the same identifier (name{page.N})". Retirar a linha ou ajustar o número depois de fechar os pré-textuais.
  - Um `]` sobrando logo depois das opções do primeiro `tikzpicture` (fig:ciclos, linha seguinte a `seta/.style={->, >=stealth, thick},` e `]`). O TikZ ignora o caractere, mas registra "Missing character" no log.
  - `\includegraphics{Brasão_UFPB.png}`: o "ã" do nome está em forma decomposta (a + til combinante). Se o arquivo no Overleaf tiver o nome em forma composta, a figura não é encontrada. Renomear para `Brasao_UFPB.png` resolve.
  - Cinco das sete figuras não estão na raiz do repositório e não há `\graphicspath`: `Brasão_UFPB.png`, `relatorio_mensal.png` (está em `saidas/v6/2026-06/`), `dash-adda.png` (não existe no repositório), `regime_ibovespa_sp500.png` (em `analises/regime_descricao/figuras/`), `fatores_vs_nefin_*.pdf` (em `regime/resultados_v2/`).
  - `pgfplots` e `titlesec` são carregados e não usados; `tikz`, `booktabs` e `tabularx` são carregados duas vezes (inofensivo).

---

## 3. Tabela completa de números (Parte 2)

A coluna "linha" foi convertida para a numeração atual (1.775 linhas). Dentro das outras colunas, menções a "linha N" ou "L N" ainda usam a numeração anterior à colagem das listas (some 141). "mem." ou "recalc." indica valor refeito em memória nesta auditoria, só com leitura dos arquivos da v6.

Fontes oficiais da v6 usadas: `config/v6.yaml`; `artefatos/v6/`; `alocacao/resultados/versoes/v6_rede_calibrada/` e `v6_sem_views_referencia/` (contra os quais `tests/test_reproducao_v6.py` compara); `saidas/v6/backtest/`; `modelagem/resultados/configuracao_final.json` (idêntico, byte a byte, a `artefatos/v6/configuracao.json`); `regime/resultados_v2/` (relatório do modelo de `artefatos/v6/regime/sjm.joblib`; apesar do nome, é o regime oficial); `mega_brain/candidates/manifest_v3.jsonl` e `custos_v3.jsonl`; as pastas de `analises/` sem sufixo de versão. Não usados por serem antigos: `resultados_v4/`, `v4/`, `configuracao_final_v4.json` e `_v5.json`, `alocacao/resultados/versoes/v1` a `v5`, `regime/resultados/` (v1), `alocacao/resultados/atribuicao_fatores.json` (13/11, 36 meses).

**Total: 694 números rastreados.** Situação: 649 batem; 14 divergem; 19 sem fonte em arquivo (a maior parte bate em recálculo em memória); 10 com descrição imprecisa (o número bate); 2 fora do código (literatura ou definição).

### 3.1 Tecnologias, Descrição da Solução e Avaliação operacional (seções 2, 3 e 5.1)

| linha | valor no texto | arquivo de origem (v6) | valor no arquivo | situação |
|---|---|---|---|---|
| 481 | Python 3.13 | `.python-version`; `pyproject.toml` (`requires-python`); `artefatos/v6/manifesto.json` | 3.13; >=3.13; 3.13.16 | bate |
| 494 | NumPy 2.5.1 | `uv.lock`; manifesto; `.venv` | 2.5.1 | bate |
| 496 | Pandas 3.0.3 | `uv.lock`; manifesto; `.venv` | 3.0.3 | bate |
| 498 | python-bcb 0.4.0 | `uv.lock`; `.venv` | 0.4.0 | bate |
| 500 | yfinance 1.5.1 | `uv.lock`; `.venv` (pyproject pede >=0.2.40) | 1.5.1 | bate |
| 502 | Anthropic 0.117.0 | `uv.lock`; `.venv` | 0.117.0 | bate |
| 504 | DSPy 3.2.1 | `uv.lock`; `.venv` | 3.2.1 | bate |
| 506 | Scikit-learn 1.9.0 | `uv.lock`; manifesto; `.venv` | 1.9.0 | bate |
| 508 | requests 2.34.2 | `uv.lock`; `.venv` | 2.34.2 | bate |
| 510 | XGBoost 3.3.0 | `uv.lock`; manifesto; `.venv` | 3.3.0 | bate |
| 512 | PyTorch 2.13.0 | `uv.lock`; manifesto; `.venv` | 2.13.0 | bate |
| 514 | SciPy 1.18.0 | `uv.lock`; `.venv` | 1.18.0 | bate |
| 516 | jumpmodels 0.1.1 | `uv.lock`; manifesto; `.venv`; referência linha 1601 ("Versão 0.1.1") | 0.1.1 | bate |
| 518 | Riskfolio-Lib 7.3.0 | `uv.lock`; manifesto; `.venv`; referência linha 1587 ("versão 7.3") | 7.3.0 | bate |
| 520 | cvxpy 1.9.2 | `uv.lock`; manifesto; `.venv` | 1.9.2 | bate |
| 522 | Dash 4.5.1 | `uv.lock`; `.venv` | 4.5.1 | bate |
| 524 | Plotly 6.9.0 | `uv.lock`; `.venv` (dependência transitiva do Dash, não está no `pyproject.toml`) | 6.9.0 | bate |
| 578 | três funcionalidades | `adda/__main__.py` (CLI), `adda/dashboard/`, código + `config/v6.yaml` | 3 | bate |
| 582 | dois ciclos | `adda/__main__.py:3-5` | decisão, pesquisa (+ "reprodução") | bate |
| 598 | Seleção das features (2019 a 2021) | `config/v6.yaml:25` | `janela_descoberta: ["2019-01-01", "2021-12-31"]` | bate |
| 661 | backtest ≈ 1,3 minuto | `analises/tempos_etapas/cli.jsonl` | 76,5 s = 1,275 min | bate |
| 661 | carteira ≈ onze segundos | `cli.jsonl` | 11,2 s | bate |
| 661 | retreino ≈ dois minutos | `cli.jsonl` | 117,5 s = 1,96 min | bate |
| 665 | quatro blocos | `config/v6.yaml`; `adda/configuracao.py:80` | alocacao, treino, dados, avaliacao (+ `nome`) | bate |
| 667 | seção 4.5 | `artigo.tex:842` | 4.5 = Previsão de retornos | **diverge (A4)** |
| 669 | ≈ 12 MB | `du -sk artefatos/v6` | 11.920 KB = 11,6 MiB | bate |
| 673 | PDF de duas páginas | `relatorio/mensal.py:141-146` | 2 páginas | bate |
| 678 | decisão em 07/2026 | `saidas/v6/2026-06/relatorio_mensal.png`; `carteira.json` | decisão jun/2026, carteira para jul/2026 | **diverge (A2)** |
| 685 | três abas | `adda/dashboard/app.py:300-304`; `tests/adda/test_dashboard.py:283` | resultados, carteira, simulacao | bate |
| 687 | fator de regime de 1 a 6 | `adda/dashboard/app.py:271` | min 1, max 6, passo 0,05 | bate |
| 687 | teto de 3% a 30% | `adda/dashboard/app.py:272` | min 3, max 30, passo 0,5 | bate |
| 687 | custo de 0 a 100 bps | `adda/dashboard/app.py:274` | min 0, max 100, passo 1 | bate |
| 687 | ≈ cinco segundos por simulação | `adda/dashboard/app.py:229`; `README.md:65` (texto fixo) | sem medição | **sem fonte (B10)** |
| 702 | tolerância de 10⁻⁹ | `tests/test_reproducao_v6.py:24` | 1e-9, e 1e-6 em `retorno_mensal` | impreciso (B1) |
| 702 | 53 meses | `regime/resultados_v2/regime_final.json` (`regime_avaliacao_online`); `config/v6.yaml:27` | 53 (jan/2022 a mai/2026) | bate |
| 702 | maior diferença 2,2 × 10⁻¹⁵ | `saidas/v6/backtest/comparacao_run_backtest.json` e `saidas/tempos_etapas/backtest/...` contra `alocacao/resultados/versoes/v6_rede_calibrada/comparacao_run_backtest.json` | 2,220e-15 em `estrategias/baseline_sem_regime/acumulado_bruto` (1.164 números; 27 diferem de zero) | bate |
| 702 | sem views idênticas | `comparacao_sem_views.json` contra `v6_sem_views_referencia/comparacao_run_backtest.json` | diferença máxima 0,0 em 1.140 números | bate |
| 702 | 368 testes | `pytest --collect-only` (informado); `tests/` | 416 coletados | **diverge (A1)** |
| 702 | macOS 26.3.1 | `sw_vers`; manifesto (`plataforma`) | 26.3.1; `macOS-26.3.1-arm64` | bate |
| 1240 | MacBook Air, chip M4 | `sysctl machdep.cpu.brand_string`, `hw.model` | Apple M4; Mac16,13 (MacBook Air 15") | bate |
| 1240 | 10 núcleos | `sysctl hw.ncpu` | 10 | bate |
| 1240 | 16 GB | `sysctl hw.memsize` | 17.179.869.184 bytes | bate |
| 1251 | 18,8 s (macro, VIX, fatores) | `cli.jsonl` | 18,8 | bate |
| 1252 | 345 termos | `analises/tempos_etapas/rodar.py:29`; `trends_amostra.py:3-4` | 168 + 141 + 30 + 6 = 345 | bate |
| 1252 | ≈ 41 min | `trends_amostra.jsonl` | média 4,20 s; 345 × 4,2 + 344 × 3 = 2.481 s = 41,35 min | bate |
| 1253 | 18,9 s (Economatica) | `cli.jsonl` (caminho com `--aceitar-divergencias`) | 18,9 | bate |
| 1254 | 11,2 s (carteira e PDF) | `cli.jsonl` | 11,2 | bate |
| 1256 | 2,0 min (retreino) | `cli.jsonl` | 117,5 s | bate (frequência: ver A3) |
| 1258 | 7,9 s (regime) | `cli.jsonl` | 7,9 | bate (frequência: ver A3) |
| 1259 | duas rodadas por rota | `analises/geracao_llm/resultado.md:11-14` | rodadas 1 e 2, structured e dspy | bate |
| 1259 | ≈ 88 min | `relatorio/resultados/tempos_execucao.jsonl` (rodada 99) + `rodar.py:30-31` | 77 × 14,36 + 61 × 37,02 + 2 × 961,6 = 5.287 s = 88,1 min | bate |
| 1260 | 24,8 min (seleção) | `tempos_execucao.jsonl`, 16 `tuning` + 4 `repontuacao` de 22/11/2026 (14:34–14:58) | 1.490,4 s = 24,84 min | bate |
| 1261 | 100 permutações cada | `tempos_execucao.jsonl` (`ablacao_semente`) | 100 por variante | bate |
| 1261 | 21,1 e 18,1 min | idem | por ativo 1.267,6 s = 21,13; macro 1.088,4 s = 18,14 | bate |
| 1263 | 1,3 min (backtest) | `cli.jsonl` | 76,5 s | bate |
| 1268 | amostra de 10 termos | `trends_amostra.jsonl` | 10 linhas | bate |
| 1272 | ≈ 49 segundos | `cli.jsonl` | 18,8 + 18,9 + 11,2 = 48,9 s | bate na soma; ciclo real: ver A3 |
| 1272 | ≈ 41 minutos, 345 termos | idem linha 1111 | 41,35 min | bate |
| 1272 | pausas de 2 a 4 s, aleatórias | `data_extraction/config.py:103`; `data_extraction/trends.py:271` | `SERPAPI_DELAY = (2.0, 4.0)`; `random.uniform` | bate |
| 1272 | 3,9 minutos | `cli.jsonl`; `rodar_cli.py:31-37` | 18,8 + 117,5 + 7,9 + 76,5 + 11,2 = 231,9 s = 3,87 min | bate; descrição imprecisa (B9) |
| 1272 | ≈ 2 minutos por ano | `cli.jsonl` | 117,5 s | bate (frequência: ver A3) |
| 1272 | ≈ duas horas e meia | soma das linhas de pesquisa | 88,1 + 24,8 + 21,1 + 18,1 = 152,2 min = 2 h 32 | bate |
| 1274 | 23 de novembro de 2026 | `cli.jsonl` (`inicio: 2026-11-23T19:35:04`) | 23/11/2026 | bate |
| 1274 | 65 ações do setor financeiro | `data/raw/economatica/acoes_completo.parquet` | 65 = subsetor Intermediários financeiros (setor Financeiro = 162; 9 no universo) | **impreciso (A5)** |
| 1274 | cobertura 94,1% | `conferencia_economatica_2026-11-23.md`; `cli.jsonl` | 94,1% | bate |
| 1274 | composição 92,5% | idem | 92,5% de 15.210 | bate |
| 1274 | mínimo de 99% | `adda/conferencia.py:27` | `MINIMO = 0.99` | bate |
| 1274 | recusado em 15,8 s | `cli.jsonl` (`codigo_saida: 2`) | 15,8 | bate |
| 1274 | ≈ 29% do Ibovespa | `data/raw/economatica/composicao_ibov.parquet` + `acoes_completo.parquet`, jul/2026 | setor Financeiro 28,99%; o que faltou (intermediários) 19,31% | **diverge do que faltou (A5)** |
| 1276 | primeiro objetivo específico | `artigo.tex:309` | objetivo 1 = disponibilizar a esteira de ponta a ponta | bate |

Faixas reais da validação (para a linha 526): τ (0, 1]; g [1, 10]; teto (0, 1]; custo [0, 0,05); volume ≥ 0;
δ > 0; histórico ≥ 12 e inteiro (`adda/configuracao.py:29-37, 121-122`).

### 3.2 Coleta, universo e dados (seções 2.2 e 4.3)

| linha | valor no texto | arquivo de origem (v6) | valor no arquivo | situação |
|---|---|---|---|---|
| 536 | escala de 0 a 100 | `trends_2026-11-21.parquet` | mín. 0, máx. 100 (344 de 345 termos têm pico 100; "Rede D Or" tem 86) | bate |
| 536 | 7/jul/2026, 287 termos | `data/raw/trends/trends_2026-07-07.parquet` (data só no nome do arquivo) | 287 pares (termo, categoria) | bate |
| 536 | 21/jul/2026, 17 termos | `trends_2026-07-21.parquet` | 304 termos; 304 − 287 = 17 novos (9 códigos, 7 empresas, 1 subsetor) | bate |
| 536 | 21/nov/2026, 41 termos | `trends_2026-11-21.parquet`; `_cache` com 41 arquivos de 21/11 | 345 termos; 345 − 304 = 41 novos (25 códigos, 16 empresas) | bate |
| 536 | total 345 termos | `trends_2026-11-21.parquet` | 345 (141 empresa, 168 código, 30 subsetor, 6 macro); 287 + 17 + 41 = 345 | bate |
| 538 | cinco termos recoletados em 21/nov/2026 | `data/raw/trends/ruido_entre_coletas.json` (commit `b5e5784`, 21/11/2026); `data_extraction/ruido_trends.py:23` | 5 termos: Petrobras, Vale, Alpargatas, Ecorodovias, crise | bate |
| 538 | 0,94 (Ecorodovias) | `ruido_entre_coletas.json` | 0,9371 | bate |
| 538 | 0,998 (Petrobras) | `ruido_entre_coletas.json` | 0,9982 | bate |
| 542 | correlação entre 0,85 e 0,98 | `regime/resultados_v2/fatores_vs_nefin.md`; recalculado | SMB 0,852; WML 0,910; HML 0,926; Mkt-Rf 0,983 (só 4 fatores) | bate (ver B2) |
| 547 | mar/2010–mai/2026 | `regime/resultados_v2/fatores_vs_nefin.md` | 03/2010 a 05/2026, 195 meses | bate |
| 800 | jan/2010 a mai/2026 | `composicao_ibov.parquet`; `config/v6.yaml:27` | janela usada na conta; 197 meses | bate |
| 800 | 168 ações | `composicao_ibov.parquet`; `universo_ibovespa.csv` | 168 tickers com peso em algum mês de 2010-01 a 2026-05 | bate |
| 800 | 141 empresas | `universo_ibovespa.csv` | 141 nomes de busca distintos na coluna `empresa` (o cadastro da Economatica tem 145 nomes brutos; a conta junta, por exemplo, Telemar/Tele Norte Leste e Oi) | bate (pela contagem de nomes de busca) |
| 800 | mediana de 70 membros por mês | `composicao_ibov.parquet` | mediana 70 (mín. 58, máx. 93) | bate |
| 800 | 25 deixaram o índice antes de 2015 | `composicao_ibov.parquet` | 25 tickers com último mês de peso < 2015-01 | bate (ver B6) |
| 802 | US$ 5 (Da, Engelberg e Gao) | literatura | fora do repositório | sem fonte |
| 802 | dois filtros | `alocacao/covariancia.py:18-56` | liquidez e histórico mínimo | bate |
| 802 | R$ 50 milhões | `config/v6.yaml:19`; `alocacao/covariancia.py:11` | 50.000 em R$ mil (coluna `Volume$\|...\|em milhares`) | bate (ver A1 sobre onde atua) |
| 802 | 24 meses de histórico | `config/v6.yaml:21`; `alocacao/covariancia.py:45` | 24 | bate |
| 806 | cinco fontes | `data_extraction/` (trends, economatica, macro, vix, fatores) | 5 | bate |
| 817 | Trends: mensal, 2010-01 | `trends_2026-11-21.parquet` | mensal; 2010-01-01 a 2026-06 (304 termos) ou 2026-07 (41 termos) | bate |
| 819 | Preço e volume: mensal, 2008-01 | `economatica/preco_volume.parquet` | mensal; primeiro mês com preço e volume 2008-01 | bate |
| 821 | Fundamentos: trimestral, 2009 (1º trim.) | `economatica/fundamentos.parquet` | `1T2009`; primeira data de balanço 2009-03-31 | bate |
| 823 | Composição: mensal, 2009-01 | `economatica/composicao_ibov.parquet` | mensal; primeiro mês com peso 2009-01 | bate |
| 825 | Ibovespa: diária, 2008-01 | `economatica/ibovespa.parquet` | diária; 2008-01-01 (primeiro valor em 2008-01-02) | bate |
| 827 | CDI: diária, 2010-01 | `macro/cdi_2026-07-07.parquet` | diária; 2010-01-04 | bate |
| 829 | Selic meta: diária, 2010-01 | `macro/selic_meta_2026-07-07.parquet` | diária (dias corridos); 2010-01-01 | bate |
| 831 | IPCA: mensal, 2010-01 | `macro/ipca_2026-07-07.parquet` | mensal; 2010-01 a 2026-05 | bate |
| 833 | PTAX: diária, 2010-01 | `macro/usd_brl_ptax_2026-07-07.parquet` | diária; 2010-01-04 | bate (fonte: ver B5) |
| 835 | VIX: diária, 2010-01 | `vix/vix_2026-07-07.parquet` | diária; 1990-01-02 | **diverge** (A4) |
| 837 | Fatores: diária, 2010-02 | `fatores/fatores_2026-11-21.parquet` | diária; 2010-03-01 | **diverge** (A3) |
| 843 | quatro grupos de termos | `data_extraction/config.py:90` | `("empresa", "ticker", "setor", "macro")` | bate |
| 843 | 6 termos macro (crise, dólar, inflação, juros, Selic, recessão) | `data_extraction/config.py:59`; snapshot | os mesmos 6 | bate |
| 843 | janela ultrapassa cinco anos → mensal | `data_extraction/config.py:68-72` | comportamento do Google; séries têm 198/199 pontos mensais | bate |
| 843 | jan/2010 a jul/2026 | `data_extraction/config.py:62,72` | `TIMEFRAME = "2010-01-01 2026-07-01"` | bate |
| 855 | Petrobras, 2022-06, 31 | `trends_2026-11-21.parquet` | 31 | bate |
| 856 | PETR4, 2022-06, 32 | idem | 32 | bate |
| 857 | subsetor, 2022-06, 68 | idem (termo `petróleo gás e biocombustíveis`) | 68 | bate |
| 858 | Selic, 2022-06, 67 | idem | 67 | bate |
| 859 | crise, 2022-06, 73 | idem | 73 | bate |
| 864 | escala de 0 a 100 | idem | 0–100 | bate |
| 873 | trimestre + 90 dias | `mega_brain/painel.py:24` | `LAG_FALLBACK_DIAS = 90` | bate |
| 873 | 86,3% | `analises/defasagens/resultado.md`; recalculado | 7.897 / 9.153 = 86,28% (data válida, ≤ 200 dias) | bate (descrição: ver B1) |
| 873 | 9.153 balanços | idem | 9.153 | bate |
| 873 | mediana de 41 dias | idem | 41 (entre as válidas) | bate |
| 873 | IPCA de M entra em M+1 | `mega_brain/painel.py:32,225-226` | `LAG_MESES_IPCA_IGPM = 1`; painel: IPCA de jan/2010 (0,75) na linha 2010-02 | bate |

### 3.3 LLMs e features (seções 2.4, 4.4 e 5.2.1)

| linha | valor no texto | arquivo de origem (v6) | valor no arquivo | situação |
|---|---|---|---|---|
| 572 | Claude Sonnet 5, `claude-sonnet-5` | `structured_prompting.py:17`; `dspy_pipeline.py:27`; `custos_v3.jsonl` (campo `modelo`) | `claude-sonnet-5` / `anthropic/claude-sonnet-5` | bate |
| 572 | 4.096 tokens (Structured) | `structured_prompting.py:97` | `max_tokens=4096` | bate |
| 572 | esforço médio (Structured) | `structured_prompting.py:100` | `"effort": "medium"` | bate |
| 572 | 8.192 tokens (DSPy) | `dspy_pipeline.py:59` | `max_tokens=8192` | bate |
| 572 | esforço alto (DSPy), "definido" | `dspy_pipeline.py:58-60` | nenhum parâmetro de esforço; padrão da API | impreciso (B5) |
| 572 | temperatura e top-p não definidos | `structured_prompting.py:95-111`; `dspy_pipeline.py:58-60` (`temperature=None` é o padrão do `dspy.LM`) | não definidos | bate (ver "Não verificado" 1) |
| 572 | 204 requisições | `custos_v3.jsonl`; `analises/geracao_llm/resultado.md:16` | 204 linhas (37 + 40 + 75 + 52) | bate com o registro; subestimado (B6) |
| 572 | US$ 12 | `analises/geracao_llm/resultado.md:11-16` | 0,87 + 0,95 + 6,07 + 4,20 = 12,09 (recalc. 12,0915) | bate com o registro; subestimado (B6) |
| 880 | jan/2019 a dez/2021 | `painel.py:381`; `config/v6.yaml` (`janela_descoberta`) | 2019-01-01 a 2021-12-31 | bate |
| 884 | seis meses finais | `validation.py:85` | `meses_truncar=6` | bate |
| 884 | mínimo de 50% não nulos | `validation.py:98-101` | `notna().mean() < 0.5` rejeita | bate |
| 884 | Spearman ≥ 0,95 | `validation.py:161,164` | `abs(...) >= 0.95` | bate (valor absoluto e escopo: B2) |
| 886 | três instruções | `mipro_optimizer_v2.py:48,314`; `trial_logs` dos programas (índices 0–2) | 3, sendo a 0 a original (linha 502) | bate; impreciso (B7) |
| 886 | seis conjuntos | `mipro_optimizer_v2.py:48,315`; `trial_logs` (índices 0–5) | 6 | bate |
| 886 | até quatro exemplos | `mipro_optimizer_v2.py:68-69` | limite 4; na prática ≤ 1 | bate; impreciso (B7) |
| 886 | dez combinações | `mipro_optimizer_v2.py:282-289`; `trial_logs` | 10 (+ programa inicial); na rodada 2, 7 das 10 com nota 0.0 | **diverge na rodada 2 (A1)** |
| 888 | duas rodadas por rota | `manifest_v3.jsonl` (campo `rodada`) | rodadas 1 e 2 | bate |
| 888 | meta de 30 aceitas | `regeracao.py:54` | `n_aceitas=30` | bate |
| 888 | limite de 90 tentativas | `regeracao.py:24,62` | 3 × 30 | bate |
| 888 | 138 tentativas | `analises/geracao_llm/resultado.md:11-16` | 31 + 30 + 37 + 40 = 138 (120 aceitas + 18 linhas de `tentativas.csv`) | bate |
| 888 | 120 aceitas, 30 em cada rota e rodada | `manifest_v3.jsonl` (recalc.) | 30 / 30 / 30 / 30 | bate |
| 888 | cinco features (Baseline) | `runner.py:23-51`; `configuracao_final.json` (`baseline`: 0, 1, 2, 3, 125) | 5 | bate |
| 888 | t−12 e t−2 | `baseline.py:22` | `shift(1)/shift(12) − 1` = t−12 e t−1 | **diverge (A2)** |
| 890 | escala de 0 a 100 | `analises/prompts_apendice/A_base_de_conhecimento.md:35` | `int 0–100` | bate |
| 890 | 120 | `manifest_v3.jsonl` | 120 | bate |
| 890 | 84 (38 + 46) | recalc. com `validation.checar_invariancia_escala` | 38 + 46 = 84 | bate; sem arquivo (B10) |
| 890 | 36 restantes, todas com Trends | recalc. | 22 + 14 = 36; todas com `trends_` | bate; sem arquivo (B10) |
| 892 | desvio 0 → indefinido | `contract.py:42` | `desvio.where(desvio != 0)` | bate |
| 910 | exposição bruta igual a um | `scoring.py:56-61` | z / Σ|z| | bate |
| 925 | √12 | `scoring.py:66` | `* np.sqrt(12)` | bate |
| 931 | dez por rota | `consolidacao.py:24` | `TOP_N_POR_ROTA = 10` | bate |
| 931 | Combined com 20 | `configuracao_final.json` | 10 + 10, sem id repetido | bate |
| 933 | 15 contra 7 (sem Trends) | `analises/features_pool/resultado.md:9-10` | DSPy 15; Structured 7 | bate |
| 933 | só uma de cada rota usa apenas o Trends | `analises/features_pool/resultado.md:16-17` (recalc.: ids 34 e 36) | 1 e 1 | bate |
| 943 | Geradas Structured 15 / 38 / 7 / 60 | `analises/features_pool/resultado.md:9` (recalc.) | 15 / 38 / 7 / 60 | bate |
| 944 | Geradas DSPy 5 / 40 / 15 / 60 | `analises/features_pool/resultado.md:10` (recalc.) | 5 / 40 / 15 / 60 | bate |
| 946 | Top-10 Structured 1 / 7 / 2 / 10 | `analises/features_pool/resultado.md:16` (recalc.) | 1 / 7 / 2 / 10 | bate |
| 947 | Top-10 DSPy 1 / 6 / 3 / 10 | `analises/features_pool/resultado.md:17` (recalc.) | 1 / 6 / 3 / 10 | bate |
| 955 | 2019 a 2021 | `painel.py:381` | idem | bate |
| 963 | 12 meses (correlação móvel) | `manifest_v3.jsonl` id 78 (`rolling(12, min_periods=6).corr`) | 12 | bate |
| 963 | +0,0527 / +1,21 | `manifest_v3.jsonl` id 78; `analises/features_pool/resultado.md:32` | 0,052734 / 1,207127 | bate |
| 965 | +0,0543 / +1,60 | `manifest_v3.jsonl` id 41; `analises/features_pool/resultado.md:69` | 0,054294 / 1,597659 | bate |
| 967 | +0,0759 / +0,67 | `manifest_v3.jsonl` id 0; `analises/ic_features/resultado.csv` | 0,075946 / 0,672207 | bate |
| 967 | t−12 e t−2 | `baseline.py:22` | t−12 e t−1 | **diverge (A2)** |
| 977 | as dez de maior IC e Sharpe | `consolidacao.py:24,34-35` | 10, por IC + Sharpe | bate |
| 979 | dados posteriores a 2021 | afirmação sobre o modelo, não do código | — | fora do código |
| 1286 | 2019 a 2021; 2022 a 2026 | `painel.py:381-382` | 2019-01 a 2021-12; 2022-01 a 2026-05 | bate |
| 1296 | Baseline 5; +0,015; +0,025; −0,19; +0,35 | `analises/ic_features/resultado.md:10,24`; médias do `resultado.csv` | 5; 0,0148; 0,0248; −0,1851; 0,3536 | bate |
| 1297 | Structured 10; +0,029; +0,003; +0,68; +0,13 | idem, linhas 11 e 25 | 10; 0,0295; 0,0028; 0,6798; 0,1338 | bate |
| 1298 | DSPy 10; +0,022; +0,002; +0,83; +0,17 | idem, linhas 12 e 26 | 10; 0,0220; 0,0017; 0,8266; 0,1697 | bate |
| 1299 | Combined 20; +0,026; +0,002; +0,75; +0,15 | idem, linhas 13 e 27 | 20; 0,0258; 0,0022; 0,7532; 0,1517 | bate |
| 1304 | jan/2022 a mai/2026 | `painel.py:382`; `causa_raiz.py:28` | 2022 a 2026-05 | bate |
| 1308 | IC cai cerca de 90% | conta: 1 − 0,0028/0,0295 = 90,6%; 1 − 0,0017/0,0220 = 92,2%; 1 − 0,0022/0,0258 = 91,3% | 90,6 / 92,2 / 91,3% | bate |
| 1308 | entre +0,002 e +0,003 | `resultado.csv` | 0,0017 a 0,0028 | bate |
| 1308 | Sharpe cai cerca de 80% | conta: 1 − 0,1338/0,6798 = 80,3%; 1 − 0,1697/0,8266 = 79,5%; 1 − 0,1517/0,7532 = 79,9% | 80,3 / 79,5 / 79,9% | bate |
| 1308 | +0,025 e +0,35 (Baseline, avaliação) | `resultado.md:10,24` | 0,0248; 0,3536 | bate |
| 1308 | momentum +0,076 → +0,057 | `resultado.csv` id 0 | 0,07595 → 0,05709 | bate |
| 1308 | valor de mercado +0,013 → −0,094 | `resultado.csv` id 2 | 0,01275 → −0,09388 (feature = −log) | número bate; leitura **diverge (A3)** |
| 1308 | 1/PL e ROE → +0,075 e +0,066 | `resultado.csv` ids 1 e 3 | 0,00169 → 0,07523; 0,01049 → 0,06585 | bate |
| 1310 | 2019 a 2021 | `painel.py:381` | idem | bate |
| 1310 | 84 candidatas | recalc. | 84 | bate; sem arquivo (B10) |
| 1310 | 13 das 20, 2010 a 2018 | `analises/estabilidade_modelos/causa_raiz.md` (T2); `causa_raiz.py:111`; `analises/README.md:9` | 13 pela média simples dos dois subperíodos; 12 pela média dos meses | bate com o arquivo; impreciso (B9) |
| 1312 | Top-10; dez | `consolidacao.py:24,85` | 10 | bate |
| 1312 | dados até 2021, só membros | nenhum script; `quadro_variacao` usa tudo (`consolidacao.py:95-97`) | — | sem fonte (B10) |
| 1312 | 0,23 (Structured) | recalc.: 0,2322; arquivado: 0,24 (`consolidacao_v3.md:24`, outro recorte) | 0,2322 | bate com o recalc.; sem fonte (B10) |
| 1312 | 0,15 (DSPy) | recalc.: 0,1495; arquivado: 0,13 (`consolidacao_v3.md:44`, outro recorte) | 0,1495 | bate com o recalc.; sem fonte (B10) |
| 1312 | 0,23 ≈ 5% de variação compartilhada | conta: 0,23² = 0,0529 | 5,3% | bate |

### 3.4 Previsão de retornos (seções 4.5 e 5.2.2)

| linha | valor no texto (contexto) | arquivo de origem (v6) | valor no arquivo | resultado |
|---|---|---|---|---|
| 998 | sequência de "12 meses" que terminam em t | `modelagem/orquestracao.py:23` (`LOOKBACK = 12`); `sequencias.py:41-42` | 12 | bate |
| 998 | LSTM "três portas"; GRU "duas portas" | literatura (não é código; usa `nn.LSTM`/`nn.GRU`, `recorrentes.py:25`) | — | não se aplica |
| 998 | "uma única camada recorrente" + linear no último estado | `modelagem/recorrentes.py:26-27, 30-32` | 1 camada; `saida[:, -1, :]` | bate |
| 998 | "70 a 90 ativos por mês" | painel da v6 (`peso_ibov` não nulo por mês) | 58 a 93; mediana 70 | **diverge** (A1) |
| 1000 | walk-forward "começa em 2010" | `mega_brain/painel.py:416-419`; contagem em memória | painel: jan/2010; 1ª linha completa jan/2011 (árvores), dez/2011 (redes) | impreciso (B2) |
| 1000 | "adiciona um ano a cada novo ciclo"; treino "até dezembro do ano anterior" | `modelagem/particao.py:37-39, 58-59` | blocos anuais; `datas < teste_inicio` | bate |
| 1000 | "12 meses completos" | `modelagem/sequencias.py:45-49` | janela de 12 sem nulo | bate |
| 1000 | "10 a 15% no treino" | sem arquivo; recálculo em memória | 2022–26: 7,4–9,9% (Baseline), 10,6–14,6% (demais); 2016–21: 10,9–24,5% | sem fonte / impreciso (B1) |
| 1000 | "2 a 5% na avaliação" | sem arquivo; recálculo em memória | 2022–26: 2,0% / 4,3% / 5,2% / 5,2%; 2016–21: 1,9% / 8,6% / 8,4% / 8,5% | sem fonte / impreciso (B1) |
| 1002 | "últimos 24 meses" de validação interna | `configuracao_final.json` → `protocolo.early_stopping.meses_validacao`; `recorrentes.py:99, 110-111` | 24 | bate |
| 1002 | "cinco épocas sem melhora" | `protocolo.early_stopping.paciencia`; `recorrentes.py:98, 121` | 5 (melhora estrita) | bate |
| 1002 | "limite de 100 épocas" | `protocolo.early_stopping.epocas_max`; `recorrentes.py:97, 123` | 100 | bate |
| 1002 | "média de 10 treinos" (todos os modelos) | `protocolo.sementes_previsao`; `orquestracao.py:57, 94, 123` | sementes 0–9, RF e XGBoost inclusive | bate |
| 1004 | "uma única semente" (versões iniciais) | `modelagem/resultados/LEIAME.md` (v5 sem `protocolo`) | 1 semente | bate (v5, por desenho) |
| 1004 | correlação 0,01 (GRU) | `analises/estabilidade_modelos/resultado.md` H1c/H3, validacao/gru | 0,01 | bate (Combined v5; B6) |
| 1004 | 0,91 (Random Forest) | idem, validacao/random_forest | 0,91 | bate (Combined v5) |
| 1004 | 0,74 (XGBoost) | idem, validacao/xgboost | 0,74 | bate (Combined v5) |
| 1006 | validação "janeiro de 2016 a dezembro de 2021" | `modelagem/tuning.py:20`; `config/v6.yaml` `janela_selecao` | 2016-01-01 a 2021-12-31 | bate |
| 1006 | "seis blocos anuais" | `particao.py:37` com a janela acima | 2016…2021 = 6 | bate |
| 1006 | "18 combinações" (ensembles) | `modelagem/tuning.py:32-33` | RF 2×3×3 = 18; XGBoost 3×3×2 = 18 | bate |
| 1006 | "12 combinações" (redes) | `modelagem/tuning.py:37`; jsonl (12 pontos distintos por config×rede) | 3×2×2 = 12 | bate |
| 1008 | "duas etapas" | `modelagem/selecao.py:93-103` | grade + repontuação | bate |
| 1008 | "três sementes" na grade | `protocolo.sementes_selecao`; jsonl etapa `grade` | [0, 1, 2] | bate |
| 1008 | "quatro que avançaram" | `selecao.py:101-103` | 1 ponto por família × 4 | bate |
| 1008 | "dez sementes" na repontuação | `selecao.py:65` (padrão `sementes_previsao`); jsonl etapa `repontuacao` (60 = 10 × 6) | 10 | bate |
| 1008 | empate se diferença "menor que 0,01" | `selecao.py:30, 37` (`melhor - notas[m] < TOLERANCIA_EMPATE`) | 0,01, operador `<` | bate |
| 1013 | legenda: "(2016 a 2021)" | `tuning.py:20` | 2016–2021 | bate |
| 1021 | Baseline: RF, 300 árvores | `configuracao_final.json` → `modelos.baseline.params.n_estimators` | 300 | bate |
| 1021 | Baseline: profundidade 3 | `…params.max_depth` | 3 | bate |
| 1021 | Baseline: mínimo 10 por folha | `…params.min_samples_leaf` | 10 | bate |
| 1021 | Baseline: nota −0,092 | `…nota_validacao` (= `notas_todos.random_forest`, repontuação com 10) | −0,092498 | bate |
| 1021 | Baseline: IC +0,0132 | `…ic_validacao` | +0,013195 | bate |
| 1023 | Structured: GRU, oculto 16 | `modelos.structured.params.hidden_size` | 16 | bate |
| 1023 | Structured: taxa 0,003 | `…taxa_aprendizado` | 0,003 | bate |
| 1023 | Structured: lote 64 | `…tamanho_lote` | 64 | bate |
| 1023 | Structured: nota −0,239 | `…nota_validacao` | −0,239375 | bate |
| 1023 | Structured: IC −0,0046 | `…ic_validacao` | −0,004644 | bate |
| 1025 | DSPy: GRU, oculto 8 | `modelos.dspy.params.hidden_size` | 8 | bate |
| 1025 | DSPy: taxa 0,003 | `…taxa_aprendizado` | 0,003 | bate |
| 1025 | DSPy: lote 64 | `…tamanho_lote` | 64 | bate |
| 1025 | DSPy: nota +0,055 | `…nota_validacao` | +0,054968 | bate |
| 1025 | DSPy: IC +0,0024 | `…ic_validacao` | +0,002428 | bate |
| 1027 | Combined: XGBoost, 300 árvores | `modelos.combined.params.n_estimators` | 300 | bate |
| 1027 | Combined: profundidade 4 | `…max_depth` | 4 | bate |
| 1027 | Combined: taxa 0,1 | `…learning_rate` | 0,1 | bate |
| 1027 | Combined: nota −0,196 | `…nota_validacao` | −0,196433 | bate |
| 1027 | Combined: IC +0,0129 | `…ic_validacao` | +0,012918 | bate |
| 1033 | IC "de 2022 a 2026" | `config/v6.yaml` `janela_avaliacao` | 2022-01-01 a 2026-05-31 | bate |
| 1317 | "16 combinações" | `validacao.csv` | 16 linhas (4 × 4) | bate |
| 1317 | "três defasagens" em todos os casos | `modelagem/avaliacao.py:55` | 3 (n = 72), 3 (n = 53), **2** (n = 17) | **diverge** (A2) |
| 1344 | validação "72 meses" | `validacao.csv`, "meses (própria)" | 72 nas 16 linhas | bate |
| 1344 | avaliação jan/2022 a mai/2026, "53 meses" | `avaliacao.csv`, "meses" | 53 (12×4 + 5) | bate |
| 1344 | subperíodo jan/2025 a mai/2026, "17 meses" | `avaliacao.csv`, "meses (holdout)"; `rodar.py:25` | 17 (12 + 5) | bate |
| 1348 | "nenhum IC é significativo a 5% na amostra comum" | `validacao.csv`, "p (comum)" | menor p = 0,0521 | bate (na amostra própria, RF/DSPy tem p = 0,044 pela normal) |
| 1348 | RF/DSPy: t = −2,02 na amostra própria | `validacao.csv`, dspy/random_forest "t (própria)" | −2,0177 | bate |
| 1348 | −1,94 na comum | idem, "t (comum)" | −1,9420 | bate |
| 1348 | p = 0,052 | idem, "p (comum)" | 0,0521 | bate |
| 1348 | "o de maior módulo" é o RF/DSPy | `validacao.csv` | −0,0382 (própria), −0,0444 (comum); 2º: RF/Combined −0,0378 e −0,0404 | bate |
| 1348 | escolhidos "entre −0,0046 e +0,0132" | `configuracao_final.json` `ic_validacao` | −0,0046; +0,0024; +0,0129; +0,0132 | bate |
| 1348 | "todos com estatística t menor que 0,6 em módulo" | `validacao.csv` "t (própria)" dos escolhidos | 0,49; −0,20; 0,12; 0,58 | bate |
| 1348 | Baseline +0,0447 (t = 1,68; p = 0,09) | `avaliacao.csv` | +0,04470; 1,6829; 0,0924 | bate |
| 1348 | Structured +0,0209 (p = 0,37) | `avaliacao.csv` | +0,02090; p 0,3657 | bate |
| 1348 | DSPy e Combined negativos; nenhum significativo a 5% | `avaliacao.csv` | −0,0068 (p 0,77); −0,0054 (p 0,79) | bate |
| 1348 | escolhido = maior IC de validação em cada configuração | `validacao.csv` | vale na amostra própria e na comum, nas 4 | bate |
| 1350 | E* mediana "uma" (GRU Structured) | `analises/early_stopping/resultado.md`; jsonl (60 treinos da repontuação) | 1 (de 1 a 6) | bate |
| 1350 | E* mediana "três" (GRU DSPy) | idem | 3 (de 1 a 8) | bate |
| 1350 | "entre 18 e 172 atualizações" | `resultado.md`, coluna "Passos no retreino" | medianas por bloco: 18–150,5 e 30–172; entre sementes 12–344 | bate como faixa das medianas por bloco (B7) |
| 1352 | Structured 2025–26: +0,0666 (t = 3,27; p = 0,001) | `avaliacao.csv` | +0,06660; 3,2697; 0,0011 | bate (ver A2 e B8) |
| 1352 | "17 meses" | `avaliacao.csv` | 17 | bate |
| 1352 | IC "cai para +0,0209" | `avaliacao.csv` | +0,02090 | bate |
| 1352 | "único IC positivo significativo" | `validacao.csv`, `avaliacao.csv` | demais positivos: maior t = 1,76 (p 0,079) | bate |

Contas derivadas refeitas:
- Sharpe implícito na nota = nota − IC (`tuning.py:29`): Baseline −0,0925 − 0,0132 = **−0,106**; Structured −0,2394 − (−0,0046) = **−0,235**; DSPy 0,0550 − 0,0024 = **+0,053**; Combined −0,1964 − 0,0129 = **−0,209**. Sustenta a frase da L869 ("as notas negativas da Baseline e da Combined, apesar do IC positivo, vêm do Sharpe"). A Structured tem nota negativa com IC também negativo, então não contradiz a frase.
- Regra de escolha com as notas reais (`notas_todos`): Baseline RF −0,092 / XGB −0,222 / LSTM −0,202 / GRU −0,181 → RF; Structured −0,757 / −0,691 / −0,715 / −0,239 → GRU; DSPy −0,572 / −0,344 / −0,489 / +0,055 → GRU; Combined −0,696 / −0,196 / −0,455 / −0,374 → XGBoost. Reproduz a tabela. A menor distância entre o 1º e o 2º é 0,089 (Baseline), então o desempate por 0,01 nunca foi acionado.
- Defasagens: 4·(72/100)^(2/9) = 3,72; 4·(53/100)^(2/9) = 3,47; 4·(17/100)^(2/9) = 2,70.

#### tab:ic-modelos, célula a célula (48 células; negritos conferidos contra a coluna `escolhido`)

| linha | valor no texto | arquivo de origem (v6) | valor no arquivo | resultado |
|---|---|---|---|---|
| 1329 | baseline/random_forest IC (própria) = +0,0132 negrito | analises/comparacao_modelos/validacao.csv | +0,013195 | bate |
| 1330 | baseline/random_forest t (própria) = +0,49 negrito | analises/comparacao_modelos/validacao.csv | +0,487886 | bate |
| 1329 | baseline/xgboost IC (própria) = +0,0073  | analises/comparacao_modelos/validacao.csv | +0,007349 | bate |
| 1330 | baseline/xgboost t (própria) = +0,30  | analises/comparacao_modelos/validacao.csv | +0,298896 | bate |
| 1329 | baseline/lstm IC (própria) = +0,0021  | analises/comparacao_modelos/validacao.csv | +0,002093 | bate |
| 1330 | baseline/lstm t (própria) = +0,08  | analises/comparacao_modelos/validacao.csv | +0,076639 | bate |
| 1329 | baseline/gru IC (própria) = -0,0059  | analises/comparacao_modelos/validacao.csv | -0,005868 | bate |
| 1330 | baseline/gru t (própria) = -0,24  | analises/comparacao_modelos/validacao.csv | -0,241467 | bate |
| 1329 | baseline/random_forest IC (2022–mai/26) = +0,0447 | analises/comparacao_modelos/avaliacao.csv | +0,044696 | bate |
| 1330 | baseline/random_forest t = +1,68 | analises/comparacao_modelos/avaliacao.csv | +1,682915 | bate |
| 1329 | baseline/random_forest IC (holdout 2025–26) = +0,0084 | analises/comparacao_modelos/avaliacao.csv | +0,008413 | bate |
| 1330 | baseline/random_forest t (holdout) = +0,34 | analises/comparacao_modelos/avaliacao.csv | +0,340310 | bate |
| 1332 | structured/random_forest IC (própria) = -0,0155  | analises/comparacao_modelos/validacao.csv | -0,015485 | bate |
| 1333 | structured/random_forest t (própria) = -0,79  | analises/comparacao_modelos/validacao.csv | -0,790331 | bate |
| 1332 | structured/xgboost IC (própria) = -0,0067  | analises/comparacao_modelos/validacao.csv | -0,006683 | bate |
| 1333 | structured/xgboost t (própria) = -0,32  | analises/comparacao_modelos/validacao.csv | -0,317806 | bate |
| 1332 | structured/lstm IC (própria) = -0,0233  | analises/comparacao_modelos/validacao.csv | -0,023289 | bate |
| 1333 | structured/lstm t (própria) = -1,00  | analises/comparacao_modelos/validacao.csv | -0,995453 | bate |
| 1332 | structured/gru IC (própria) = -0,0046 negrito | analises/comparacao_modelos/validacao.csv | -0,004644 | bate |
| 1333 | structured/gru t (própria) = -0,20 negrito | analises/comparacao_modelos/validacao.csv | -0,201728 | bate |
| 1332 | structured/gru IC (2022–mai/26) = +0,0209 | analises/comparacao_modelos/avaliacao.csv | +0,020903 | bate |
| 1333 | structured/gru t = +0,90 | analises/comparacao_modelos/avaliacao.csv | +0,904617 | bate |
| 1332 | structured/gru IC (holdout 2025–26) = +0,0666 | analises/comparacao_modelos/avaliacao.csv | +0,066602 | bate |
| 1333 | structured/gru t (holdout) = +3,27 | analises/comparacao_modelos/avaliacao.csv | +3,269721 | bate |
| 1335 | dspy/random_forest IC (própria) = -0,0382  | analises/comparacao_modelos/validacao.csv | -0,038152 | bate |
| 1336 | dspy/random_forest t (própria) = -2,02  | analises/comparacao_modelos/validacao.csv | -2,017676 | bate |
| 1335 | dspy/xgboost IC (própria) = -0,0064  | analises/comparacao_modelos/validacao.csv | -0,006395 | bate |
| 1336 | dspy/xgboost t (própria) = -0,39  | analises/comparacao_modelos/validacao.csv | -0,386148 | bate |
| 1335 | dspy/lstm IC (própria) = -0,0241  | analises/comparacao_modelos/validacao.csv | -0,024144 | bate |
| 1336 | dspy/lstm t (própria) = -1,05  | analises/comparacao_modelos/validacao.csv | -1,049575 | bate |
| 1335 | dspy/gru IC (própria) = +0,0024 negrito | analises/comparacao_modelos/validacao.csv | +0,002428 | bate |
| 1336 | dspy/gru t (própria) = +0,12 negrito | analises/comparacao_modelos/validacao.csv | +0,116640 | bate |
| 1335 | dspy/gru IC (2022–mai/26) = -0,0068 | analises/comparacao_modelos/avaliacao.csv | -0,006814 | bate |
| 1336 | dspy/gru t = -0,29 | analises/comparacao_modelos/avaliacao.csv | -0,293652 | bate |
| 1335 | dspy/gru IC (holdout 2025–26) = +0,0158 | analises/comparacao_modelos/avaliacao.csv | +0,015805 | bate |
| 1336 | dspy/gru t (holdout) = +0,36 | analises/comparacao_modelos/avaliacao.csv | +0,355359 | bate |
| 1338 | combined/random_forest IC (própria) = -0,0378  | analises/comparacao_modelos/validacao.csv | -0,037832 | bate |
| 1339 | combined/random_forest t (própria) = -1,89  | analises/comparacao_modelos/validacao.csv | -1,887397 | bate |
| 1338 | combined/xgboost IC (própria) = +0,0129 negrito | analises/comparacao_modelos/validacao.csv | +0,012918 | bate |
| 1339 | combined/xgboost t (própria) = +0,58 negrito | analises/comparacao_modelos/validacao.csv | +0,579188 | bate |
| 1338 | combined/lstm IC (própria) = -0,0204  | analises/comparacao_modelos/validacao.csv | -0,020418 | bate |
| 1339 | combined/lstm t (própria) = -0,76  | analises/comparacao_modelos/validacao.csv | -0,755448 | bate |
| 1338 | combined/gru IC (própria) = -0,0094  | analises/comparacao_modelos/validacao.csv | -0,009364 | bate |
| 1339 | combined/gru t (própria) = -0,40  | analises/comparacao_modelos/validacao.csv | -0,403281 | bate |
| 1338 | combined/xgboost IC (2022–mai/26) = -0,0054 | analises/comparacao_modelos/avaliacao.csv | -0,005417 | bate |
| 1339 | combined/xgboost t = -0,26 | analises/comparacao_modelos/avaliacao.csv | -0,262809 | bate |
| 1338 | combined/xgboost IC (holdout 2025–26) = +0,0424 | analises/comparacao_modelos/avaliacao.csv | +0,042393 | bate |
| 1339 | combined/xgboost t (holdout) = +1,76 | analises/comparacao_modelos/avaliacao.csv | +1,755718 | bate |

### 3.5 Regimes (seções 4.6 e 5.2.3)

Fontes v6: `regime/resultados_v2/` (relatório do modelo oficial, comparado pelo teste de reprodução),
`artefatos/v6/regime/sjm.joblib` (manifesto de 22/11), `analises/adf_kpss/resultado.md|csv` (25/11),
`analises/regime_descricao/tabelas/` (23/11, script confere contra a grade v2 e o artefato).
"mem." = recálculo em memória com painel e artefato v6.

| linha | valor no texto | arquivo de origem (v6) | valor no arquivo | status |
|---|---|---|---|---|
| 1056 | oito séries mensais | `artefatos/v6/manifesto.json` `regime.colunas`; `regime/dados.py:15,26-27,42-43,98` | 8 colunas | bate |
| 1086 | treino mar/2010–dez/2021 (testes) | `analises/adf_kpss/resultado.md` l.3 | 03/2010 a 12/2021 (142 meses) | bate |
| 1086 | "com constante" | `analises/adf_kpss/rodar.py:52` (`"c"`) | regressão `c` nas 8 entradas | bate |
| 1086, 1090 | "ambos a 5%" | `rodar.py:43` | `p_adf < 0.05`, `p_kpss > 0.05` | bate |
| 1086 | ΔCDI: p = 0,505 no ADF | `resultado.csv` | 0,50497 | bate |
| 1086 | ΔCDI: p ≥ 0,10 no KPSS | `resultado.csv` | 0,1 (borda da tabela) | bate |
| 1067–1081 | 7 "Estacionária", 1 "Inconclusiva" (CDI) | `resultado.md` | 7 estacionárias, `delta_cdi` inconclusiva | bate (refeito em mem.: iguais) |
| 1090 | câmbio e crise não estacionários em nível, com ou sem tendência | `resultado.md` | câmbio: não estacionária / inconclusiva; crise: não estacionária / inconclusiva | bate |
| 1090 | CDI não estacionário em nível em nenhuma especificação | `resultado.md` | inconclusiva (c) / não estacionária (ct) | impreciso (B6) |
| 1092 | treino mar/2010–dez/2021 | `regime_final.json["janela_treino"]` | 2010-03-01, 2021-12-01 | bate |
| 1092 | avaliação jan/2022–mai/2026 | `regime_final.json["janela_avaliacao"]`; `config/v6.yaml` | 2022-01-01, 2026-05-01 | bate |
| 1092 | três desvios-padrão | `regime/sjm.py:42` | `DataClipperStd(mul=3.0)` | bate |
| 1092 | dois estados | `regime/executar.py:23` | `N_COMPONENTS = 2` | bate |
| 1092 | λ ∈ {0, 1, 2, 5, 10, 20, 50} | `regime/sjm.py:81` | `(0, 1, 2, 5, 10, 20, 50)` | bate (ressalva B8) |
| 1092 | κ² ∈ {2, 3, 4, 6, 8} | `regime/sjm.py:82` | `grade_max_feats=(2, 3, 4, 6, 8)` | bate |
| 1102, 1121, 1140 | persistência mínima de 3 meses | `regime/sjm.py:83,112` | `persistencia_minima = 3.0`, operador `>=` | bate |
| 1107, 1142 | λ = 5, κ² = 4 | `regime/executar.py:24-25`; manifesto | 5.0 e 4.0 | bate |
| 1121 | 2011 = segundo semestre (jul–dez) | sem código (`.claude/etapa_4_status.md:83`) | "estresse jul-dez/2011" | sem fonte em código (B10) |
| 1121 | Covid = fev/2020–fev/2021 | sem código (idem) | "fev/2020-fev/2021" | sem fonte em código (B10) |
| 1121 | 2012–2019 calmo | sem código (registro diz "calmo 2012-2020") | — | sem fonte em código (B10) |
| 1121 | λ = 5, 10, 20: toda a pandemia em estresse, todo 2012–2019 calmo | mem. (κ² = 4) | 13/13 e 0/96 nos três | bate |
| 1121 | λ = 5 marca 5 dos 6 meses de 2011 | mem.; `regime_final.json["regime_treino"]` | jul–nov = 1, dez = 0 | bate |
| 1121 | os outros dois marcam os seis | mem. | λ = 10: 6/6; λ = 20: 6/6 | bate |
| 1121 | maior separação é a do λ = 5 (entre 5, 10, 20) | `grid_search.csv` | 0,1044 > 0,0941 > 0,0627 | bate |
| 1121, 1142 | com λ = 5, todos os κ² dão os mesmos pesos e estados | `grid_search.csv` (5 linhas iguais); mem. | rótulos, online e w idênticos nos 5 κ² | bate |
| 1123 | ajustado com dados até dez/2021 | manifesto `fim_treino` | 2021-12-01 | bate |
| 1123 | série de 2010 a 2026 | mem. (`regime_por_mes`) | 2010-03 a 2026-06, 196 meses | bate |
| 1123 | rótulo de t usa IPCA de t − 1 | `mega_brain/painel.py:32,226` | `LAG_MESES_IPCA_IGPM = 1` | bate |
| 1134 | 142 meses | `regime_final.json["regime_treino"]` | 142 entradas | bate |
| 1371 | λ = 0: 2,3 / 0,157 / 60 | `grid_search.csv` (0, 4) | 2,328 = 142/61; 0,15706; 60 | bate |
| 1372 | λ = 1: 10,9 / 0,128 / 12 | (1, 4) | 10,923 = 142/13; 0,12820; 12 | bate |
| 1373 | λ = 2: 12,9 / 0,130 / 10 | (2, 4) | 12,909 = 142/11; 0,13016; 10 | bate |
| 1374 | λ = 5: 20,3 / 0,104 / 6 | (5, 4) | 20,286 = 142/7; 0,10439; 6 | bate |
| 1375 | λ = 10: 23,7 / 0,094 / 5 | (10, 4) | 23,667 = 142/6; 0,09415; 5 | bate |
| 1376 | λ = 20: 47,3 / 0,063 / 2 | (20, 4) | 47,333 = 142/3; 0,06274; 2 | bate |
| 1377 | λ = 50: 142,0 / 0,000 / 0 | (50, 4) | 142,0; 0,0; 0 | bate |
| 1371 | λ = 0: 83% / 54% / 55% | sem arquivo; mem. | 5/6 = 83,3%; 7/13 = 53,8%; 53/96 = 55,2% | bate (sem fonte, B10) |
| 1372 | λ = 1: 67% / 85% / 2% | sem arquivo; mem. | 4/6 = 66,7%; 11/13 = 84,6%; 2/96 = 2,1% | bate (sem fonte) |
| 1373 | λ = 2: 67% / 85% / 2% | sem arquivo; mem. | 4/6; 11/13; 2/96 | bate (sem fonte) |
| 1374 | λ = 5: 83% / 100% / 0% | `regime_final.json["regime_treino"]` | 5/6; 13/13; 0/96 | bate |
| 1375 | λ = 10: 100% / 100% / 0% | sem arquivo; mem. | 6/6; 13/13; 0/96 | bate (sem fonte) |
| 1376 | λ = 20: 100% / 100% / 0% | sem arquivo; mem. | 6/6; 13/13; 0/96 | bate (sem fonte) |
| 1377 | λ = 50: 0% / 0% / 0% | sem arquivo; mem. | 0/6; 0/13; 0/96 | bate (sem fonte) |
| 1371–1377 | estresse na avaliação: 26, 8, 8, 10, 12, 22, 0 | `configuracoes_sjm.md` (λ = 1, 2, 5, 10: 8, 8, 10, 12); `regime_final.json` (10); mem. para 0, 20, 50 | 26, 8, 8, 10, 12, 22, 0 (de 53) | bate (0, 20 e 50 sem fonte) |
| 1382 | 2011 = jul–dez; Covid = fev/2020–fev/2021; online jan/2022–mai/2026 | idem acima | — | bate com o recálculo |
| 1386 | λ = 0: 60 trocas, 2,3 meses, 55% | `grid_search.csv`; mem. | 60; 2,328; 55,2% | bate |
| 1386 | λ = 50 não troca, tudo calmo | `grid_search.csv`; mem. | 0 trocas, 0 meses em estresse | bate |
| 1386 | λ = 2 de maior separação entre as válidas | `grid_search.csv` | (1, 2): 0,154, válida | impreciso (B1) |
| 1386 | λ = 2 deixa parte da pandemia no calmo | mem. | nov e dez/2020 calmos (11/13) | bate |
| 1386 | λ = 20: mar/2010–dez/2011 e fev/2020–dez/2021 | mem. | blocos 2010-03..2011-12 e 2020-02..2021-12 | bate (sem fonte em arquivo) |
| 1386 | λ = 20 tem a menor separação das três | `grid_search.csv` | 0,063 < 0,094 < 0,104 | bate |
| 1386 | λ = 20 em estresse de jan/2022 a out/2023 | mem. | 2022-01..2023-10 = 22 meses | bate (sem fonte em arquivo) |
| 1388 | VIX 0,958 | `regime_final.json` 0,9789² ; artefato `modelo.w` | 0,9583 | bate |
| 1388 | cerca de 72% | conta | 0,9583 / 1,3229 = 72,4% | bate |
| 1388 | vol. do fator de mercado 0,279 | 0,5283² ; `modelo.w` | 0,2791 | bate |
| 1388 | aproximadamente 21% | conta | 0,2791 / 1,3229 = 21,1% | bate |
| 1388 | outras seis: cerca de 7% | conta | (1,3229 − 0,9583 − 0,2791) / 1,3229 = 6,5% | bate (arredondamento; 6,46%) |
| 1388 | IPCA 0,059 | 0,2434² ; `modelo.w` | 0,0593 | bate |
| 1388 | demais abaixo de 0,02 | `modelo.w` | câmbio 0,0170; WML 0,0035; crise 0,0031; ΔCDI 0,0020; Ibov 0,0007 | bate |
| 1388 | atenção a crise 0,003 | 0,0557² ; `modelo.w` | 0,0031 | bate |
| 1388 | soma dos pesos 1,32 | `modelo.w.sum()` | 1,3229 | bate |
| 1388 | √2 ≈ 1,41 | `sparse_jump.py:366` | `np.sqrt(2)` = 1,4142 | bate |
| 1388 | κ² entre 2 e 8 dão o mesmo resultado | `grid_search.csv`; mem. | idem linha 980 | bate |
| 1390 | treino: +1,57% contra +0,28% | `por_estado_ibov.md` (online) | +1,57% e +0,28% | bate |
| 1390 | avaliação: +1,24% contra +0,86% | `por_estado_ibov.md` | +1,24% e +0,86% | bate |
| 1390 | 10 meses de estresse, todos em 2022 | `regime_final.json`; `regime_sem_crise.json` | fev e abr–dez/2022 | bate (ressalva B3) |
| 1401 | Treino calmo: 114 / +0,66% / 5,51% / +0,28% / 15,8 | `por_estado_ibov.md`; mem. | 114 / +0,66% / 5,51% / +0,28% / 15,8 | bate |
| 1402 | Treino estresse: 28 / −0,03% / 9,16% / +1,57% / 29,2 | idem | 28 / −0,03% / 9,16% / +1,57% / 29,2 | bate |
| 1404 | Avaliação calmo: 43 / +1,48% / 4,78% / +0,86% / 17,1 | idem | 43 / +1,48% / 4,78% / +0,86% / 17,1 | bate |
| 1405 | Avaliação estresse: 10 / −0,62% / 6,21% / +1,24% / 26,5 | idem | 10 / −0,62% / 6,21% / +1,24% / 26,5 | bate |
| 1414 | corr(ΔVIX, S&P 500) em torno de −0,8 | `correlacao_vix.md`; mem. | −0,81 (treino), −0,79 (avaliação) | bate |
| 1414 | corr(ΔVIX, Ibovespa) de −0,51 para −0,24 | `correlacao_vix.md`; mem. | −0,507 e −0,242 | bate |
| 1414 | estresse em 2022 (guerra) | `regime_final.json` | começa em fev/2022 | bate |
| 1414 | 2015–2016 ignorado | mem. (online) | ago–set/2015 em estresse | impreciso (B4) |
| 1419, 1421 | 2010 a 2026; linha em jan/2022 | `analises/regime_descricao/rodar.py:148,158-171` | fundo = online até mai/2026; `axvline(INICIO_AVALIACAO)` | bate |

### 3.6 Alocação e carteiras (seções 4.7, 5.2.4, 5.2.6 e 5.2.8)

#### 2.1 Texto corrido, equações e quadro de configuração

| linha | valor no texto (contexto) | arquivo de origem (v6) | valor no arquivo | situação |
|---|---|---|---|---|
| 1154 | "ao menos 24 meses de histórico" | `alocacao/parametros.py:21`; `config/v6.yaml:21` | 24 | bate |
| 1154 | "média de 84 ativos por mês" | `saidas/v6/backtest/pesos.csv` (ativos da estratégia `equal_weighted` por mês); recálculo com `covariancia.membros_investiveis` | 84,000 | bate |
| 1154 | "variando entre 79 e 87" | idem | mínimo 79 (abr e mai/2026), máximo 87 (dez/2023) | bate |
| 1156 | "fevereiro de 2010" (início dos retornos) | `alocacao/covariancia.py:23,66-70`; painel começa em 2010-01 | primeiro retorno em 2010-02; último usado em t−1 | bate |
| 1156 | "C_enc = (1−a)C + aI" | `alocacao/covariancia.py:100-103` | `(1 - intensidade) * correlacao + intensidade * np.eye(...)` | bate |
| 1156 | "últimos 60 meses" | `alocacao/covariancia.py:15,81` | `JANELA_LEDOIT_WOLF = 60` | bate (ver B2) |
| 1156 | "entre 0,13 e 0,21" | sem arquivo persistido; recálculo mês a mês com `covariancia.intensidade_ledoit_wolf` | 0,1326 (set/2025) a 0,2093 (fev/2022) | bate |
| 1156 | "média de 0,175" | idem | 0,1747 | bate |
| 1158 | "δ_t = 2,5" de contingência | `alocacao/parametros.py:20`; `config/v6.yaml:20`; `covariancia.py:167` | 2,5 quando δ ≤ 0 | bate |
| 1158 | "negativa nos 53 meses" | recálculo com `covariancia.delta_mercado_detalhado`; `analises/README.md:32` | 53 de 53 | bate |
| 1158 | "entre −0,62 e −0,17" | sem arquivo persistido; recálculo | −0,6165 (abr/2023) a −0,1685 (mar/2026) | bate (ver B4) |
| 1163 | Q = Π + IC·σ·z | `alocacao/views.py:59-61` | `pi + ic * volatilidade * z`; z com desvio ddof = 1 entre os ativos com view; σ = raiz da diagonal de Σ_t | bate |
| 1170 | Ω = g·τ·diag(PΣP') | `alocacao/views.py:29-30`; `alocacao/backtest.py:74,78,80` | `tau * variancias` vezes `fator_omega` | bate |
| 1176 | posterior do BL | `alocacao/black_litterman.py:17-24` | mesma forma (M = [(τΣ)⁻¹ + P'Ω⁻¹P]⁻¹) | bate |
| 1181 | "τ = 0,05" | `alocacao/parametros.py:15`; `config/v6.yaml:16` | 0,05 | bate |
| 1181 | "se cancela … não altera os pesos" | álgebra; teste em set/2022 com τ = 0,01, 0,5 e 1,0 | diferença máxima de peso 7e-16 | bate |
| 1183 | "g = 1 … g = 2" | `alocacao/regime.py:3-10`; `alocacao/parametros.py:16`; `config/v6.yaml:15` | 1,0 e 2,0 | bate |
| 1183 | "cai de 1/2 para 1/3" | álgebra: (μ−Π)/(Q−Π) = 1/(1+g) com Σ diagonal; teste com `posterior_black_litterman` | 0,5000 e 0,3333 | bate |
| 1186 | w = (1/g)·w_mkt + (1−1/g)·w_MV | álgebra: da condição de 1ª ordem δΣw_mkt − gδΣw + λ1 = 0 e da soma 1 sai λ/(gδ) = (1−1/g)/(1'Σ⁻¹1) | confere | bate |
| 1198 | "0 ≤ w_i ≤ 0,10" e aversão g·δ/2 | `alocacao/markowitz.py:20-21`; `alocacao/backtest.py:85`; `parametros.py:17` | teto 0,10; `(delta / 2) * quad_form`, com `delta * fator_delta` | bate |
| 1202 | "w_mkt/(1+τ)" | álgebra: sem views M = τΣ, e [δ(1+τ)Σ]⁻¹·δΣ·w_mkt = w_mkt/(1+τ); comentário em `alocacao/backtest.py:82-84` | confere | bate |
| 1204 | "teto de 10%" | `alocacao/parametros.py:17` | 0,10 | bate |
| 1204 | "½ Σ\|w_t − w_{t−1}\|" | `alocacao/backtest.py:155` | `pesos.diff().abs().sum(axis=1, min_count=1) / 2` | bate |
| 1204 | "20 bps por perna", "2 × giro × 0,20%" | `alocacao/parametros.py:18`; `alocacao/backtest.py:197` | 0,0020; `2 * turnover.fillna(0.0) * custo_bps` | bate |
| 1215 | "24 meses" | `alocacao/parametros.py:21` | 24 | bate |
| 1217 | "desde 2010", "60 meses" | `alocacao/covariancia.py:66-70,15` | retornos desde fev/2010; 60 | bate |
| 1218 | "2,5 quando negativa (53 de 53 meses)" | `alocacao/covariancia.py:167`; recálculo | 2,5; 53 de 53 | bate |
| 1219 | "sem views se IC ≤ 0" | `alocacao/views.py:53-54` | `if not np.isfinite(ic) or ic <= 0` | bate |
| 1220 | "0,05 (não altera os pesos)" | `alocacao/parametros.py:15`; teste | 0,05; 7e-16 | bate |
| 1221 | "1 no calmo e 2 no estresse, aplicado a Ω e a δ" | `alocacao/regime.py:10`; `alocacao/backtest.py:78-85` | confere | bate |
| 1222 | "teto de 10%" | `alocacao/markowitz.py:21` | soma 1, w ≥ 0, w ≤ teto | bate |
| 1223 | "20 bps por perna sobre o giro entre pesos-alvo" | `alocacao/backtest.py:155,197` | confere | bate |
| 1426 | "janeiro de 2022 a maio de 2026" | `config/v6.yaml:27` | meses de formação; retornos de fev/2022 a jun/2026 | bate (ver B6) |
| 1426 | CDI "70,8%" | `analises/carteiras/tabelas/carteiras_principal.md`; recálculo (CDI de fev/2022 a jun/2026) | +70,811% | bate |
| 1426 | CDI "12,9% ao ano" | idem; conta: 1,70811^(12/53) − 1 | 12,887% | bate |
| 1426 | Baseline sem regime "Sharpe de +0,01" | JSON oficial `estrategias.baseline_sem_regime.sharpe_liquido` | +0,01059 (média do excesso de +0,18% ao ano, com acumulado de 62,3% abaixo de 70,8%) | bate |
| 1429 | legenda "janeiro de 2022 a maio de 2026" | `config/v6.yaml:27` | 53 meses de formação | bate (ver B6) |
| 1459 | "20 bps", "10%" | `alocacao/parametros.py:17-18`; `backtest_alternativos.py:103` | 0,0020; teto 0,10 nas três de Markowitz | bate |
| 1463 | "58,8%" BL sem views | JSON sem views `combined_com_regime.acumulado_liquido` | 0,58836 | bate |
| 1463 | "53,4%" Ibovespa | JSON oficial `ibovespa.acumulado_bruto` | 0,53396 | bate |
| 1463 | "+2,0% a +57,3%" | JSON oficial `mean_variance.max_ret` e `min_risk`, `acumulado_liquido` | 0,02045 e 0,57265 | bate (ver A2 e A3) |
| 1465 | DSPy "0,6 ponto percentual a mais" | conta: 59,393 − 58,836 | 0,557 | bate |
| 1465 | Baseline "1,3 ponto abaixo" | conta: 58,836 − 57,524 | 1,312 | bate |
| 1465 | Combined "23,7 pontos abaixo" | conta: 58,836 − 35,145 | 23,691 | bate |
| 1465 | "46,5% contra 61,3%" (antes dos custos) | JSON `combined_com_regime.acumulado_bruto` (calibradas e sem views) | 0,46515 e 0,61255 | bate |
| 1465 | "giro de 0,39 ao mês" | JSON `combined_com_regime.turnover_medio` | 0,39039 | bate |
| 1465 | "mais de cinco vezes o da referência" | conta: 0,39039 / 0,07200 | 5,42 | bate |
| 1465 | Baseline sem regime "62,3%" | JSON `baseline_sem_regime.acumulado_liquido` | 0,62308 | bate |
| 1465 | "3,5 pontos acima da referência" | conta: 62,308 − 58,797 (sem views, sem regime) | 3,511 | bate |
| 1465 | setores (menos em intermediários financeiros, petróleo e mineração; mais em energia elétrica e telecomunicações) | `analises/setores/tabelas/setores_medios.md` | referência contra Ibovespa: 16,2/17,8; 14,3/16,6; 11,8/14,0; 12,0/10,7; 3,9/1,6 | bate (ver B8) |
| 1465 | 2025–2026 "não teve meses identificados como estresse" | `regime/resultados_v2/regime_final.json` (`regime_avaliacao_online`) | os 10 meses de estresse são de 2022 | bate |
| 1465 | Ibovespa "36,4%" | JSON `holdout_2025_2026.ibovespa.acumulado_bruto` | 0,36381 | bate |
| 1465 | referência "36,8%" | JSON sem views `holdout_2025_2026.estrategias.combined_com_regime.acumulado_liquido`; `carteiras_2025_26.md` | 0,36799 | bate |
| 1465 | Combined "32,6%" | JSON `holdout_2025_2026.estrategias.combined_com_regime.acumulado_liquido` | 0,32563 | bate |
| 1511 | legenda "janeiro de 2022 a maio de 2026" | `config/v6.yaml:27` | meses de formação | bate (ver B6) |
| 1531 | "volatilidade das quatro carteiras" | `carteiras_principal.md` (sem → com) | 16,7→16,4; 17,8→17,4; 18,0→17,6; 19,3→18,6 | bate |
| 1531 | "drawdown máximo de três delas" | idem | −18,2→−17,3; −18,7→−17,6; −26,0→−19,2; Baseline piora | bate |
| 1531 | Baseline "de −13,5% para −14,8%" | idem; recálculo de `pesos.csv` | −13,540 e −14,767 | bate |
| 1531 | "−0,4" (Baseline, canal Ω) | conta: 61,9 − 62,3 (`sensibilidade_decomposicao_regime.md`, uma casa) | −0,4 | bate |
| 1531 | "+1,2" (DSPy, canal Ω) | conta: 57,8 − 56,6 | +1,2 | bate |
| 1531 | "+5,0 pontos" (Combined, canal Ω) | conta: 28,4 − 23,4 | +5,0 | bate |
| 1531 | "perda de 5,5 pontos da Baseline no canal de δ" | conta: 56,8 − 62,3 | −5,5 | bate |
| 1531 | "IC negativo na avaliação" (Combined) | JSON `qualidade_previsoes.combined.janela_toda.ic_medio` | −0,00542 | bate |
| 1531 | "Os 10 meses de estresse … todos em 2022" | `regime/resultados_v2/regime_final.json` | fev e abr a dez de 2022 (10 de 53) | bate |
| 1533 | "setembro de 2022, mês de estresse" | `analises/estudo_caso/carteira.json` (`regime`: 1) | estresse | bate |
| 1533 | "de 2,5 para 5,0" | `analises/estudo_caso/resultado.md` | δ usado 2,50; δ·g = 5,00 | bate |
| 1533 | VIVT3 "teto de 10%" | `resultado.md` | +10,0% | bate |
| 1533 | VIVT3 "0,9% no Ibovespa" | `resultado.md` (referência renormalizada) | 0,87% (0,84% no índice) | bate (ver B9) |
| 1533 | "0,03 ponto percentual acima" | `resultado.md`, Q − Π | +0,03% (0,034) | bate |
| 1533 | CPFE3 "4,9%" e EGIE3 "4,1%" | `resultado.md` | +4,9% e +4,1% | bate |
| 1533 | "0,3% e 0,5% no índice" | `resultado.md` | 0,3% e 0,5% | bate |
| 1533 | VALE3 "16,3% do índice" | `resultado.md` (referência renormalizada) | 16,32% (15,81% no índice) | bate (ver B9) |
| 1533 | distância "0,50" | recálculo de `pesos.csv` (sem views com × sem regime, set/2022) | 0,49996 | bate |
| 1533 | distância "0,115" | recálculo de `pesos.csv` (Combined × sem views, com regime) | 0,11454 | bate |
| 1533 | "Sem regime … 0,41" | recálculo de `pesos.csv` (Combined × sem views, sem regime) | 0,41192 | bate (ver B10) |
| 1533 | Sharpe melhora na Combined e na DSPy, piora na Baseline, se mantém sem views | JSON oficial `sharpe_liquido` (sem → com) | −0,291→−0,197; −0,023→−0,004; +0,011→−0,034; −0,007→−0,011 | bate (sem views: −0,01 nas duas, a duas casas) |
| 1577 | legenda "janeiro de 2022 a maio de 2026" | `config/v6.yaml:27` | meses de formação | bate (ver B6) |
| 1606 | "Com g = 1, a carteira equivale à versão sem regime" | `analises/sensibilidade/rodar.py:99-100` (assert); tabelas | 23,4/−26,0 e 58,8/−18,2 iguais às linhas sem regime | bate |
| 1610 | "de 23,4% com g = 1 a 38,3% com g = 4" | `sensibilidade_g_regime.md` | 23,4; 29,9; 35,1; 37,9; 38,3 (crescente) | bate |
| 1610 | "de −26,0% para −17,7%" | idem | −26,0; −21,8; −19,2; −17,9; −17,7 | bate |
| 1610 | "entre 56,7% e 58,8%" (BL sem views) | idem | 58,8; 57,3; 58,8; 57,8; 56,7 | bate |
| 1610 | Baseline "sem regime (62,3%)" | idem | +62,3% | bate |
| 1610 | Baseline "entre 56,1% e 57,5% nos demais" | idem | 57,0; 57,5; 57,0; 56,1 | bate |
| 1612 | "53,5% e 52,7%" com teto de 15% e 20% | `sensibilidade_teto_por_ativo.md` | +53,5% e +52,7% | bate |
| 1612 | "Ibovespa (53,4%)" | JSON oficial | 0,53396 | bate |
| 1612 | "teto de 10% … maior retorno na Baseline e na DSPy" | `sensibilidade_teto_por_ativo.md` | Baseline 55,6/57,5/54,1/53,6; DSPy 55,9/59,4/54,7/53,6 | bate |
| 1612 | Combined "com 5% (36,6%)" | idem | 36,6/35,1/31,4/30,5 | bate |
| 1614 | "65,1% e 63,4%" sem custo | `sensibilidade_custo_por_perna.md`; JSON `acumulado_bruto` | 0,65103 e 0,63352 | bate |
| 1614 | "61,3% do BL sem views" | idem | 0,61255 | bate |
| 1614 | giro "0,23 e 0,12, contra 0,07" | JSON `turnover_medio` | 0,2274; 0,1178; 0,0720 | bate |
| 1614 | "20 bps (57,5% contra 58,8%)" | `sensibilidade_custo_por_perna.md` | +57,5% e +58,8% | bate |
| 1614 | "50 bps (53,6% contra 55,3%)" | idem | +53,6% e +55,3% (com 20 bps a DSPy ainda está acima: 59,4 contra 58,8) | bate |
| 1614 | "46,5% contra 61,3%" | idem | +46,5% e +61,3% | bate |
| 1614 | "−2,3% com 100 bps" | idem | −2,3% | bate |
| 1614 | "volatilidade … praticamente não muda com o custo" | idem | 16,4→16,4; 17,6→17,8; 18,6→18,6; 17,4→17,6 | bate |
| 1614 | "sempre com poucos pontos percentuais de diferença" | `sensibilidade_custo_por_perna.md` | Baseline −8,5 (50 bps) e −19,0 (100 bps) contra a referência | **diverge (A1)** |
| 1614 | "a Combined fica abaixo dela em todas as variações" | três tabelas de sensibilidade | nas 13 variações a Combined fica abaixo (menor distância: 14,8 pontos, sem custo) | bate |
| 1614 | "Nenhuma … maior que CDI (70,8%)" | três tabelas de sensibilidade | maior acumulado: Baseline sem custo, 65,1% | bate |

#### 2.2 Células das tabelas (geradas por script; 147 células, nenhuma diverge)


| linha | valor no texto (contexto) | arquivo de origem (v6) | valor no arquivo | situação |
|---|---|---|---|---|
| 1439 | tab:carteiras — Baseline com — Acum.: +57,5% | `analises/carteiras/tabelas/carteiras_principal.md` (+57,5%) | recalculado de `saidas/v6/backtest/pesos.csv`: +57.524; JSON oficial `acumulado_liquido` +57.524 | bate |
| 1439 | tab:carteiras — Baseline com — Anual.: +10,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+10,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +10.836 | bate |
| 1439 | tab:carteiras — Baseline com — Vol.: 16,4% | `analises/carteiras/tabelas/carteiras_principal.md` (16,4%) | recalculado de `saidas/v6/backtest/pesos.csv`: +16.363 | bate |
| 1439 | tab:carteiras — Baseline com — Sharpe: -0,03 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,03) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0341; JSON oficial `sharpe_liquido` -0.0341 | bate |
| 1439 | tab:carteiras — Baseline com — Drawdown: -14,8% | `analises/carteiras/tabelas/carteiras_principal.md` (-14,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: -14.767 | bate |
| 1439 | tab:carteiras — Baseline com — Giro: 0,23 | `analises/carteiras/tabelas/carteiras_principal.md` (0,23) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.2274; JSON oficial `turnover_medio` 0.2274 | bate |
| 1440 | tab:carteiras — Baseline sem — Acum.: +62,3% | `analises/carteiras/tabelas/carteiras_principal.md` (+62,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: +62.308; JSON oficial `acumulado_liquido` +62.308 | bate |
| 1440 | tab:carteiras — Baseline sem — Anual.: +11,6% | `analises/carteiras/tabelas/carteiras_principal.md` (+11,6%) | recalculado de `saidas/v6/backtest/pesos.csv`: +11.590 | bate |
| 1440 | tab:carteiras — Baseline sem — Vol.: 16,7% | `analises/carteiras/tabelas/carteiras_principal.md` (16,7%) | recalculado de `saidas/v6/backtest/pesos.csv`: +16.660 | bate |
| 1440 | tab:carteiras — Baseline sem — Sharpe: +0,01 | `analises/carteiras/tabelas/carteiras_principal.md` (+0,01) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0106; JSON oficial `sharpe_liquido` +0.0106 | bate |
| 1440 | tab:carteiras — Baseline sem — Drawdown: -13,5% | `analises/carteiras/tabelas/carteiras_principal.md` (-13,5%) | recalculado de `saidas/v6/backtest/pesos.csv`: -13.540 | bate |
| 1440 | tab:carteiras — Baseline sem — Giro: 0,23 | `analises/carteiras/tabelas/carteiras_principal.md` (0,23) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.2273; JSON oficial `turnover_medio` 0.2273 | bate |
| 1441 | tab:carteiras — Sem views com — Acum.: +58,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+58,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +58.836; JSON oficial `acumulado_liquido` +58.836 | bate |
| 1441 | tab:carteiras — Sem views com — Anual.: +11,0% | `analises/carteiras/tabelas/carteiras_principal.md` (+11,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: +11.045 | bate |
| 1441 | tab:carteiras — Sem views com — Vol.: 17,4% | `analises/carteiras/tabelas/carteiras_principal.md` (17,4%) | recalculado de `saidas/v6/backtest/pesos.csv`: +17.424 | bate |
| 1441 | tab:carteiras — Sem views com — Sharpe: -0,01 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,01) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0108; JSON oficial `sharpe_liquido` -0.0108 | bate |
| 1441 | tab:carteiras — Sem views com — Drawdown: -17,3% | `analises/carteiras/tabelas/carteiras_principal.md` (-17,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: -17.335 | bate |
| 1441 | tab:carteiras — Sem views com — Giro: 0,07 | `analises/carteiras/tabelas/carteiras_principal.md` (0,07) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0720; JSON oficial `turnover_medio` 0.0720 | bate |
| 1442 | tab:carteiras — Sem views sem — Acum.: +58,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+58,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +58.797; JSON oficial `acumulado_liquido` +58.797 | bate |
| 1442 | tab:carteiras — Sem views sem — Anual.: +11,0% | `analises/carteiras/tabelas/carteiras_principal.md` (+11,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: +11.038 | bate |
| 1442 | tab:carteiras — Sem views sem — Vol.: 17,8% | `analises/carteiras/tabelas/carteiras_principal.md` (17,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +17.809 | bate |
| 1442 | tab:carteiras — Sem views sem — Sharpe: -0,01 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,01) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0067; JSON oficial `sharpe_liquido` -0.0067 | bate |
| 1442 | tab:carteiras — Sem views sem — Drawdown: -18,2% | `analises/carteiras/tabelas/carteiras_principal.md` (-18,2%) | recalculado de `saidas/v6/backtest/pesos.csv`: -18.152 | bate |
| 1442 | tab:carteiras — Sem views sem — Giro: 0,04 | `analises/carteiras/tabelas/carteiras_principal.md` (0,04) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0388; JSON oficial `turnover_medio` 0.0388 | bate |
| 1443 | tab:carteiras — DSPy com — Acum.: +59,4% | `analises/carteiras/tabelas/carteiras_principal.md` (+59,4%) | recalculado de `saidas/v6/backtest/pesos.csv`: +59.393; JSON oficial `acumulado_liquido` +59.393 | bate |
| 1443 | tab:carteiras — DSPy com — Anual.: +11,1% | `analises/carteiras/tabelas/carteiras_principal.md` (+11,1%) | recalculado de `saidas/v6/backtest/pesos.csv`: +11.133 | bate |
| 1443 | tab:carteiras — DSPy com — Vol.: 17,6% | `analises/carteiras/tabelas/carteiras_principal.md` (17,6%) | recalculado de `saidas/v6/backtest/pesos.csv`: +17.646 | bate |
| 1443 | tab:carteiras — DSPy com — Sharpe: 0,00 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,00) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0038; JSON oficial `sharpe_liquido` -0.0038 | bate |
| 1443 | tab:carteiras — DSPy com — Drawdown: -17,6% | `analises/carteiras/tabelas/carteiras_principal.md` (-17,6%) | recalculado de `saidas/v6/backtest/pesos.csv`: -17.585 | bate |
| 1443 | tab:carteiras — DSPy com — Giro: 0,12 | `analises/carteiras/tabelas/carteiras_principal.md` (0,12) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.1178; JSON oficial `turnover_medio` 0.1178 | bate |
| 1444 | tab:carteiras — DSPy sem — Acum.: +56,6% | `analises/carteiras/tabelas/carteiras_principal.md` (+56,6%) | recalculado de `saidas/v6/backtest/pesos.csv`: +56.606; JSON oficial `acumulado_liquido` +56.606 | bate |
| 1444 | tab:carteiras — DSPy sem — Anual.: +10,7% | `analises/carteiras/tabelas/carteiras_principal.md` (+10,7%) | recalculado de `saidas/v6/backtest/pesos.csv`: +10.690 | bate |
| 1444 | tab:carteiras — DSPy sem — Vol.: 18,0% | `analises/carteiras/tabelas/carteiras_principal.md` (18,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: +17.966 | bate |
| 1444 | tab:carteiras — DSPy sem — Sharpe: -0,02 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,02) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0226; JSON oficial `sharpe_liquido` -0.0226 | bate |
| 1444 | tab:carteiras — DSPy sem — Drawdown: -18,7% | `analises/carteiras/tabelas/carteiras_principal.md` (-18,7%) | recalculado de `saidas/v6/backtest/pesos.csv`: -18.741 | bate |
| 1444 | tab:carteiras — DSPy sem — Giro: 0,09 | `analises/carteiras/tabelas/carteiras_principal.md` (0,09) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0931; JSON oficial `turnover_medio` 0.0931 | bate |
| 1445 | tab:carteiras — Combined com — Acum.: +35,1% | `analises/carteiras/tabelas/carteiras_principal.md` (+35,1%) | recalculado de `saidas/v6/backtest/pesos.csv`: +35.145; JSON oficial `acumulado_liquido` +35.145 | bate |
| 1445 | tab:carteiras — Combined com — Anual.: +7,1% | `analises/carteiras/tabelas/carteiras_principal.md` (+7,1%) | recalculado de `saidas/v6/backtest/pesos.csv`: +7.057 | bate |
| 1445 | tab:carteiras — Combined com — Vol.: 18,6% | `analises/carteiras/tabelas/carteiras_principal.md` (18,6%) | recalculado de `saidas/v6/backtest/pesos.csv`: +18.639 | bate |
| 1445 | tab:carteiras — Combined com — Sharpe: -0,20 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,20) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.1970; JSON oficial `sharpe_liquido` -0.1970 | bate |
| 1445 | tab:carteiras — Combined com — Drawdown: -19,2% | `analises/carteiras/tabelas/carteiras_principal.md` (-19,2%) | recalculado de `saidas/v6/backtest/pesos.csv`: -19.249 | bate |
| 1445 | tab:carteiras — Combined com — Giro: 0,39 | `analises/carteiras/tabelas/carteiras_principal.md` (0,39) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.3904; JSON oficial `turnover_medio` 0.3904 | bate |
| 1446 | tab:carteiras — Combined sem — Acum.: +23,4% | `analises/carteiras/tabelas/carteiras_principal.md` (+23,4%) | recalculado de `saidas/v6/backtest/pesos.csv`: +23.444; JSON oficial `acumulado_liquido` +23.444 | bate |
| 1446 | tab:carteiras — Combined sem — Anual.: +4,9% | `analises/carteiras/tabelas/carteiras_principal.md` (+4,9%) | recalculado de `saidas/v6/backtest/pesos.csv`: +4.884 | bate |
| 1446 | tab:carteiras — Combined sem — Vol.: 19,3% | `analises/carteiras/tabelas/carteiras_principal.md` (19,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: +19.273 | bate |
| 1446 | tab:carteiras — Combined sem — Sharpe: -0,29 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,29) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.2906; JSON oficial `sharpe_liquido` -0.2906 | bate |
| 1446 | tab:carteiras — Combined sem — Drawdown: -26,0% | `analises/carteiras/tabelas/carteiras_principal.md` (-26,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: -26.045 | bate |
| 1446 | tab:carteiras — Combined sem — Giro: 0,42 | `analises/carteiras/tabelas/carteiras_principal.md` (0,42) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.4246; JSON oficial `turnover_medio` 0.4246 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Acum.: +57,3% | `analises/carteiras/tabelas/carteiras_principal.md` (+57,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: +57.265; JSON oficial `acumulado_liquido` +57.265 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Anual.: +10,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+10,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +10.795 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Vol.: 14,0% | `analises/carteiras/tabelas/carteiras_principal.md` (14,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: +13.958 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Sharpe: -0,07 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,07) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.0675; JSON oficial `sharpe_liquido` -0.0675 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Drawdown: -15,5% | `analises/carteiras/tabelas/carteiras_principal.md` (-15,5%) | recalculado de `saidas/v6/backtest/pesos.csv`: -15.534 | bate |
| 1448 | tab:carteiras — Markowitz, mínimo risco — Giro: 0,05 | `analises/carteiras/tabelas/carteiras_principal.md` (0,05) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0464; JSON oficial `turnover_medio` 0.0464 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Acum.: +2,0% | `analises/carteiras/tabelas/carteiras_principal.md` (+2,0%) | recalculado de `saidas/v6/backtest/pesos.csv`: +2.045; JSON oficial `acumulado_liquido` +2.045 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Anual.: +0,5% | `analises/carteiras/tabelas/carteiras_principal.md` (+0,5%) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.459 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Vol.: 20,4% | `analises/carteiras/tabelas/carteiras_principal.md` (20,4%) | recalculado de `saidas/v6/backtest/pesos.csv`: +20.395 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Sharpe: -0,47 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,47) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.4744; JSON oficial `sharpe_liquido` -0.4744 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Drawdown: -22,3% | `analises/carteiras/tabelas/carteiras_principal.md` (-22,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: -22.342 | bate |
| 1449 | tab:carteiras — Markowitz, máximo retorno — Giro: 0,08 | `analises/carteiras/tabelas/carteiras_principal.md` (0,08) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0820; JSON oficial `turnover_medio` 0.0820 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Acum.: +19,7% | `analises/carteiras/tabelas/carteiras_principal.md` (+19,7%) | recalculado de `saidas/v6/backtest/pesos.csv`: +19.692; JSON oficial `acumulado_liquido` +19.692 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Anual.: +4,2% | `analises/carteiras/tabelas/carteiras_principal.md` (+4,2%) | recalculado de `saidas/v6/backtest/pesos.csv`: +4.154 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Vol.: 16,8% | `analises/carteiras/tabelas/carteiras_principal.md` (16,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +16.834 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Sharpe: -0,40 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,40) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.3991; JSON oficial `sharpe_liquido` -0.3991 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Drawdown: -18,8% | `analises/carteiras/tabelas/carteiras_principal.md` (-18,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: -18.782 | bate |
| 1450 | tab:carteiras — Markowitz, máximo Sharpe — Giro: 0,07 | `analises/carteiras/tabelas/carteiras_principal.md` (0,07) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0664; JSON oficial `turnover_medio` 0.0664 | bate |
| 1451 | tab:carteiras — Pesos iguais — Acum.: +5,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+5,8%) | recalculado de `saidas/v6/backtest/pesos.csv`: +5.779; JSON oficial `acumulado_liquido` +5.779 | bate |
| 1451 | tab:carteiras — Pesos iguais — Anual.: +1,3% | `analises/carteiras/tabelas/carteiras_principal.md` (+1,3%) | recalculado de `saidas/v6/backtest/pesos.csv`: +1.280 | bate |
| 1451 | tab:carteiras — Pesos iguais — Vol.: 21,2% | `analises/carteiras/tabelas/carteiras_principal.md` (21,2%) | recalculado de `saidas/v6/backtest/pesos.csv`: +21.238 | bate |
| 1451 | tab:carteiras — Pesos iguais — Sharpe: -0,41 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,41) | recalculado de `saidas/v6/backtest/pesos.csv`: -0.4096; JSON oficial `sharpe_liquido` -0.4096 | bate |
| 1451 | tab:carteiras — Pesos iguais — Drawdown: -24,7% | `analises/carteiras/tabelas/carteiras_principal.md` (-24,7%) | recalculado de `saidas/v6/backtest/pesos.csv`: -24.656 | bate |
| 1451 | tab:carteiras — Pesos iguais — Giro: 0,01 | `analises/carteiras/tabelas/carteiras_principal.md` (0,01) | recalculado de `saidas/v6/backtest/pesos.csv`: +0.0109; JSON oficial `turnover_medio` 0.0109 | bate |
| 1453 | tab:carteiras — Ibovespa — Acum.: +53,4% | `analises/carteiras/tabelas/carteiras_principal.md` (+53,4%) | recalculado do painel v6 (`ibovespa.parquet`, retornos de fev/2022 a jun/2026): +53.396; JSON oficial `ibovespa.acumulado_bruto` +53.396 | bate |
| 1453 | tab:carteiras — Ibovespa — Anual.: +10,2% | `analises/carteiras/tabelas/carteiras_principal.md` (+10,2%) | recalculado do painel v6 (`ibovespa.parquet`, retornos de fev/2022 a jun/2026): +10.172 | bate |
| 1453 | tab:carteiras — Ibovespa — Vol.: 17,4% | `analises/carteiras/tabelas/carteiras_principal.md` (17,4%) | recalculado do painel v6 (`ibovespa.parquet`, retornos de fev/2022 a jun/2026): +17.389; JSON `vol_mensal`×√12 = 17.389 | bate |
| 1453 | tab:carteiras — Ibovespa — Sharpe: -0,06 | `analises/carteiras/tabelas/carteiras_principal.md` (-0,06) | recalculado do painel v6 (`ibovespa.parquet`, retornos de fev/2022 a jun/2026): -0.0563; JSON oficial `ibovespa.sharpe_bruto` -0.0563 | bate |
| 1453 | tab:carteiras — Ibovespa — Drawdown: -17,9% | `analises/carteiras/tabelas/carteiras_principal.md` (-17,9%) | recalculado do painel v6 (`ibovespa.parquet`, retornos de fev/2022 a jun/2026): -17.881; JSON `max_drawdown` -17.881 | bate |
| 1454 | tab:carteiras — CDI — Acum.: +70,8% | `analises/carteiras/tabelas/carteiras_principal.md` (+70,8%) | recalculado do painel v6 (CDI de fev/2022 a jun/2026): +70.811 | bate |
| 1454 | tab:carteiras — CDI — Anual.: +12,9% | `analises/carteiras/tabelas/carteiras_principal.md` (+12,9%) | recalculado do painel v6 (CDI de fev/2022 a jun/2026): +12.887 | bate |
| 1519 | tab:decomposicao-regime — BL Baseline — Sem regime: +62,3% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +62,3% (linha “nenhum (sem regime)”) | bate |
| 1519 | tab:decomposicao-regime — BL Baseline — Só em Ω: +61,9% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +61,9% (linha “só no Ω”) | bate |
| 1519 | tab:decomposicao-regime — BL Baseline — Só em δ: +56,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +56,8% (linha “só no δ”) | bate |
| 1519 | tab:decomposicao-regime — BL Baseline — Em Ω e δ: +57,5% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +57,5% (linha “Ω e δ (com regime, oficial)”) | bate |
| 1520 | tab:decomposicao-regime — BL sem views — Sem regime: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +58,8% (linha “nenhum (sem regime)”) | bate |
| 1520 | tab:decomposicao-regime — BL sem views — Só em Ω: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +58,8% (linha “só no Ω”) | bate |
| 1520 | tab:decomposicao-regime — BL sem views — Só em δ: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +58,8% (linha “só no δ”) | bate |
| 1520 | tab:decomposicao-regime — BL sem views — Em Ω e δ: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +58,8% (linha “Ω e δ (com regime, oficial)”) | bate |
| 1521 | tab:decomposicao-regime — BL DSPy — Sem regime: +56,6% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +56,6% (linha “nenhum (sem regime)”) | bate |
| 1521 | tab:decomposicao-regime — BL DSPy — Só em Ω: +57,8% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +57,8% (linha “só no Ω”) | bate |
| 1521 | tab:decomposicao-regime — BL DSPy — Só em δ: +59,3% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +59,3% (linha “só no δ”) | bate |
| 1521 | tab:decomposicao-regime — BL DSPy — Em Ω e δ: +59,4% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +59,4% (linha “Ω e δ (com regime, oficial)”) | bate |
| 1522 | tab:decomposicao-regime — BL Combined — Sem regime: +23,4% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +23,4% (linha “nenhum (sem regime)”) | bate |
| 1522 | tab:decomposicao-regime — BL Combined — Só em Ω: +28,4% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +28,4% (linha “só no Ω”) | bate |
| 1522 | tab:decomposicao-regime — BL Combined — Só em δ: +32,0% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +32,0% (linha “só no δ”) | bate |
| 1522 | tab:decomposicao-regime — BL Combined — Em Ω e δ: +35,1% | `analises/sensibilidade/tabelas/sensibilidade_decomposicao_regime.md` | +35,1% (linha “Ω e δ (com regime, oficial)”) | bate |
| 1587 | tab:sensibilidade — g = 1,0 — BL Combined — Acum.: +23,4% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +23,4% | bate |
| 1587 | tab:sensibilidade — g = 1,0 — BL Combined — Drawdown: -26,0% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -26,0% | bate |
| 1587 | tab:sensibilidade — g = 1,0 — BL sem views — Acum.: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +58,8% | bate |
| 1587 | tab:sensibilidade — g = 1,0 — BL sem views — Drawdown: -18,2% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -18,2% | bate |
| 1588 | tab:sensibilidade — g = 1,5 — BL Combined — Acum.: +29,9% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +29,9% | bate |
| 1588 | tab:sensibilidade — g = 1,5 — BL Combined — Drawdown: -21,8% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -21,8% | bate |
| 1588 | tab:sensibilidade — g = 1,5 — BL sem views — Acum.: +57,3% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +57,3% | bate |
| 1588 | tab:sensibilidade — g = 1,5 — BL sem views — Drawdown: -17,6% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -17,6% | bate |
| 1589 | tab:sensibilidade — g = 2,0 — BL Combined — Acum.: +35,1% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +35,1% | bate |
| 1589 | tab:sensibilidade — g = 2,0 — BL Combined — Drawdown: -19,2% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -19,2% | bate |
| 1589 | tab:sensibilidade — g = 2,0 — BL sem views — Acum.: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +58,8% | bate |
| 1589 | tab:sensibilidade — g = 2,0 — BL sem views — Drawdown: -17,3% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -17,3% | bate |
| 1590 | tab:sensibilidade — g = 3,0 — BL Combined — Acum.: +37,9% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +37,9% | bate |
| 1590 | tab:sensibilidade — g = 3,0 — BL Combined — Drawdown: -17,9% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -17,9% | bate |
| 1590 | tab:sensibilidade — g = 3,0 — BL sem views — Acum.: +57,8% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +57,8% | bate |
| 1590 | tab:sensibilidade — g = 3,0 — BL sem views — Drawdown: -17,6% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -17,6% | bate |
| 1591 | tab:sensibilidade — g = 4,0 — BL Combined — Acum.: +38,3% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +38,3% | bate |
| 1591 | tab:sensibilidade — g = 4,0 — BL Combined — Drawdown: -17,7% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -17,7% | bate |
| 1591 | tab:sensibilidade — g = 4,0 — BL sem views — Acum.: +56,7% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | +56,7% | bate |
| 1591 | tab:sensibilidade — g = 4,0 — BL sem views — Drawdown: -18,0% | `analises/sensibilidade/tabelas/sensibilidade_g_regime.md` | -18,0% | bate |
| 1593 | tab:sensibilidade — teto = 5% — BL Combined — Acum.: +36,6% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +36,6% | bate |
| 1593 | tab:sensibilidade — teto = 5% — BL Combined — Drawdown: -18,2% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -18,2% | bate |
| 1593 | tab:sensibilidade — teto = 5% — BL sem views — Acum.: +55,1% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +55,1% | bate |
| 1593 | tab:sensibilidade — teto = 5% — BL sem views — Drawdown: -17,7% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -17,7% | bate |
| 1594 | tab:sensibilidade — teto = 10% — BL Combined — Acum.: +35,1% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +35,1% | bate |
| 1594 | tab:sensibilidade — teto = 10% — BL Combined — Drawdown: -19,2% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -19,2% | bate |
| 1594 | tab:sensibilidade — teto = 10% — BL sem views — Acum.: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +58,8% | bate |
| 1594 | tab:sensibilidade — teto = 10% — BL sem views — Drawdown: -17,3% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -17,3% | bate |
| 1595 | tab:sensibilidade — teto = 15% — BL Combined — Acum.: +31,4% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +31,4% | bate |
| 1595 | tab:sensibilidade — teto = 15% — BL Combined — Drawdown: -21,1% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -21,1% | bate |
| 1595 | tab:sensibilidade — teto = 15% — BL sem views — Acum.: +53,5% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +53,5% | bate |
| 1595 | tab:sensibilidade — teto = 15% — BL sem views — Drawdown: -17,5% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -17,5% | bate |
| 1596 | tab:sensibilidade — teto = 20% — BL Combined — Acum.: +30,5% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +30,5% | bate |
| 1596 | tab:sensibilidade — teto = 20% — BL Combined — Drawdown: -21,6% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -21,6% | bate |
| 1596 | tab:sensibilidade — teto = 20% — BL sem views — Acum.: +52,7% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | +52,7% | bate |
| 1596 | tab:sensibilidade — teto = 20% — BL sem views — Drawdown: -17,6% | `analises/sensibilidade/tabelas/sensibilidade_teto_por_ativo.md` | -17,6% | bate |
| 1598 | tab:sensibilidade — custo = 0 bps — BL Combined — Acum.: +46,5% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +46,5% | bate |
| 1598 | tab:sensibilidade — custo = 0 bps — BL Combined — Drawdown: -18,1% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -18,1% | bate |
| 1598 | tab:sensibilidade — custo = 0 bps — BL sem views — Acum.: +61,3% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +61,3% | bate |
| 1598 | tab:sensibilidade — custo = 0 bps — BL sem views — Drawdown: -17,0% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -17,0% | bate |
| 1599 | tab:sensibilidade — custo = 20 bps — BL Combined — Acum.: +35,1% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +35,1% | bate |
| 1599 | tab:sensibilidade — custo = 20 bps — BL Combined — Drawdown: -19,2% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -19,2% | bate |
| 1599 | tab:sensibilidade — custo = 20 bps — BL sem views — Acum.: +58,8% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +58,8% | bate |
| 1599 | tab:sensibilidade — custo = 20 bps — BL sem views — Drawdown: -17,3% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -17,3% | bate |
| 1600 | tab:sensibilidade — custo = 50 bps — BL Combined — Acum.: +19,7% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +19,7% | bate |
| 1600 | tab:sensibilidade — custo = 50 bps — BL Combined — Drawdown: -21,0% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -21,0% | bate |
| 1600 | tab:sensibilidade — custo = 50 bps — BL sem views — Acum.: +55,3% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +55,3% | bate |
| 1600 | tab:sensibilidade — custo = 50 bps — BL sem views — Drawdown: -17,9% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -17,9% | bate |
| 1601 | tab:sensibilidade — custo = 100 bps — BL Combined — Acum.: -2,3% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -2,3% | bate |
| 1601 | tab:sensibilidade — custo = 100 bps — BL Combined — Drawdown: -26,1% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -26,1% | bate |
| 1601 | tab:sensibilidade — custo = 100 bps — BL sem views — Acum.: +49,5% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | +49,5% | bate |
| 1601 | tab:sensibilidade — custo = 100 bps — BL sem views — Drawdown: -18,7% | `analises/sensibilidade/tabelas/sensibilidade_custo_por_perna.md` | -18,7% | bate |

### 3.7 Ablação e atribuição (seções 5.2.5 e 5.2.7)

Fontes v6: `analises/ablacao/resultados/` (cabeçalho "v6", `VERSAO = "v6"`, original igual ao JSON oficial); `analises/atribuicao/resultado.csv` e `.md` (cabeçalho "v6"; o script confere mês a mês contra o JSON oficial, `rodar.py:74-77`; commitados e sem alteração). Os números da ablação foram recalculados dos `.jsonl`; os da atribuição foram **refeitos de forma independente** com `saidas/v6/backtest/pesos.csv`, os retornos de `v6_rede_calibrada/comparacao_run_backtest.json`, o CDI do painel e `data/raw/fatores/fatores_2026-11-21.parquet`, e bateram em 4 casas com o CSV.

`alocacao/resultados/atribuicao_fatores.json` **não é da v6** (13/11, 36 meses, outro conjunto de fatores) e não foi usado.

| linha | valor no texto | arquivo de origem | valor no arquivo | situação |
|---|---|---|---|---|
| 1477 | duas versões de 100 sementes | `trends_por_ativo.jsonl`, `trends_macro.jsonl` | 100 linhas cada, sementes 0–99 | bate |
| 1480 | jan/2022 a mai/2026 | `mega_brain/painel.py:382` | `("2022-01-01", "2026-05-31")` | bate |
| 1488 | Original IC −0,0054 | `regime_sem_crise.json` → `regime_original.ic_medio`; JSON oficial | −0,005417 | bate |
| 1488 | Original +35,1% | idem, `acumulado_liquido` | 0,351445 | bate |
| 1488 | Original Sharpe −0,20 | idem, `sharpe_liquido` | −0,196982 | bate |
| 1488 | Original drawdown −19,2% | idem, `max_drawdown_liquido`; refeito com `pesos.csv` | −0,192486 (bruto oficial: −0,1806) | bate (líquido) |
| 1490 | por ativo: IC −0,0025 ± 0,0120 | `.jsonl` recalculado | −0,002546 ± 0,012024 | bate |
| 1490 | +33,8% ± 7,6% | idem | 0,338064 ± 0,076237 | bate |
| 1490 | −0,24 ± 0,07 | idem | −0,239396 ± 0,074369 | bate |
| 1490 | −17,2% ± 1,2% | idem | −0,172054 ± 0,011557 | bate |
| 1491 | p = 0,56 / 0,40 / 0,30 / 0,95 | idem: k = 56 / 39 / 29 / 95 | 57/101 = 0,564; 40/101 = 0,396; 30/101 = 0,297; 96/101 = 0,950 | bate |
| 1493 | macro: IC −0,0095 ± 0,0106 | idem | −0,009521 ± 0,010646 | bate |
| 1493 | +33,4% ± 5,5% | idem | 0,334357 ± 0,055305 | bate |
| 1493 | −0,23 ± 0,05 | idem | −0,228941 ± 0,052694 | bate |
| 1493 | −17,9% ± 1,1% | idem | −0,179252 ± 0,010742 | bate |
| 1494 | p = 0,32 / 0,39 / 0,29 / 0,90 | idem: k = 31 / 38 / 28 / 90 | 32/101 = 0,317; 39/101 = 0,386; 29/101 = 0,287; 91/101 = 0,901 | bate |
| 1499 | (k+1)/(n+1), n = 100, igual ou melhor | `resumo.py:38-40` | `((valores >= original).sum() + 1) / (len(valores) + 1)` | bate |
| 1503 | p entre 0,29 e 0,56 (IC, retorno, Sharpe) | acima | 0,56; 0,40; 0,30; 0,32; 0,39; 0,29 | bate |
| 1503 | 95 e 90 das 100 com perda igual ou menor | `.jsonl` | k = 95 e k = 90 (nenhum empate) | bate |
| 1503 | IC 2025–2026, p = 0,02 | `.jsonl`, `ic_holdout` | original 0,0424; embaralhado −0,0069 ± 0,0203; k = 1; p = 2/101 = 0,0198 | bate |
| 1503 | doze testes | `resumo.py:27-34` | 6 métricas × 2 versões | bate (ver B2) |
| 1503 | Bonferroni 0,24 | conta | 0,0198 × 12 = 0,2376 | bate |
| 1503 | t = 1,76 | `analises/comparacao_modelos/avaliacao.md:10` | +1,7557 (17 meses; 2 defasagens) | bate (ver A2) |
| 1503 | peso 0,003 da atenção a crise | `regime/resultados_v2/regime_final.json` → `feat_weights.delta_trends_crise` | 0,0557; ao quadrado 0,0031 (mesma convenção da linha 1247: 0,9789² = 0,958) | bate |
| 1503 | não altera nenhum mês | `regime_sem_crise.json` → `meses_que_mudaram`; `regime/resultados_sem_crise/regime_final.json` | `[]`; 0 diferenças nos 142 meses de treino e nos 53 da avaliação (online e retrospectivo) | bate |
| 1538 | três defasagens | `analises/atribuicao/rodar.py:50-51` | floor(4·(53/100)^(2/9)) = floor(3,47) = 3 | bate |
| 1540 | α líquido −0,22% (Combined) | `resultado.csv`, carhart/total/com/liquido | −0,2225 (t −0,87) | bate |
| 1540 | α líquido +0,15% (DSPy) | idem | +0,1457 (t +0,74) | bate |
| 1540 | t abaixo de 0,9 em módulo | idem | −0,41; +0,52; +0,74; −0,87 | bate |
| 1540 | beta 1,05 a 1,12 | idem | 1,0476; 1,0800; 1,0723; 1,1160 | bate (com regime) |
| 1540 | R² 0,91 a 0,97 | idem | 0,9422; 0,9667; 0,9625; 0,9145 | bate (com regime) |
| 1540 | Ibovespa R² 0,97 | idem, ibovespa/carhart | 0,97498 | bate |
| 1543 | jan/2022 a mai/2026 | `resultado.md:4-5` | carteiras de jan/2022 a mai/2026; retornos de fev/2022 a jun/2026; n = 53 | bate |
| 1551 | Baseline α líq. −0,18 (−1,70) | `resultado.csv`, carhart/ativo/com/liquido | −0,1842 (−1,6989) | bate |
| 1551 | α bruto −0,12 (−1,16) | idem, bruto | −0,1234 (−1,1646) | bate |
| 1551 | Mkt−Rf −0,03 (−1,94) | líquido | −0,0323 (−1,9363) | bate |
| 1551 | SMB +0,04 (1,07) | líquido | +0,0371 (1,0665) | bate |
| 1551 | HML −0,01 (−0,35) | líquido | −0,0103 (−0,3460) | bate |
| 1551 | WML +0,09 (3,42) | líquido | +0,0925 (3,4193) | bate |
| 1551 | R² 0,34 | líquido | 0,3445 | bate |
| 1554 | DSPy α líq. +0,05 (1,30) | idem | +0,0544 (1,2954) | bate |
| 1554 | α bruto +0,07 (1,70) | bruto | +0,0730 (1,6974) | bate |
| 1554 | Mkt−Rf −0,01 (−0,90) | líquido | −0,0077 (−0,9044) | bate |
| 1554 | SMB −0,02 (−1,74) | líquido | −0,0155 (−1,7448) | bate |
| 1554 | HML +0,02 (1,84) | líquido | +0,0174 (1,8385) | bate |
| 1554 | WML −0,03 (−3,51) | líquido | −0,0335 (−3,5102) | bate |
| 1554 | R² 0,21 | líquido | 0,2057 | bate |
| 1557 | Combined α líq. −0,31 (−2,33) | idem | −0,3138 (−2,3313) | bate |
| 1557 | α bruto −0,19 (−1,37) | bruto | −0,1892 (−1,3699) | bate |
| 1557 | Mkt−Rf +0,04 (0,59) | líquido | +0,0361 (0,5914) | bate |
| 1557 | SMB −0,02 (−0,26) | líquido | −0,0154 (−0,2577) | bate |
| 1557 | HML +0,06 (1,38) | líquido | +0,0620 (1,3801) | bate |
| 1557 | WML 0,00 (−0,11) | líquido | −0,0046 (−0,1135) | bate |
| 1557 | R² 0,05 | líquido | 0,0479 | bate |
| 1563 | coeficientes são os do retorno líquido | `rodar.py:144-147` | `coef(r, …)` com `r` = linha `liquido` | bate |
| 1567 | (0,09; t = 3,42) | linha 1410 | 0,0925; 3,4193 | bate |
| 1567 | (−0,03; t = −3,51) | linha 1413 | −0,0335; −3,5102 | bate |
| 1567 | −0,31% (t = −2,33) | linha 1416 | −0,3138; −2,3313 (p = 0,020) | bate |
| 1567 | cerca de −3,7% ao ano | conta | composto: (1 − 0,003138)^12 − 1 = −3,70%; simples: −3,77% | bate (composto) |
| 1567 | −0,19% (t = −1,37) | linha 1416 | −0,1892; −1,3699 | bate |
| 1567 | custos ≈ 0,12 p.p. | conta | 0,3138 − 0,1892 = 0,1246 | bate (ver B5) |
| 1567 | perto de 40% da perda | conta | 0,1246 / 0,3138 = 39,7% | bate |
| 1567 | R² 0,05 | linha 1416 | 0,0479 | bate |
| 1567 | sem regime −0,48% (t = −2,14) | `resultado.csv`, combined/sem/carhart/ativo/liquido | −0,4811; −2,1447 (p = 0,032) | bate |
| 1567 | único α ativo significativo a 5% | `resultado.csv`, carhart/ativo, coluna `p_alfa` | Combined líq.: 0,020 (com), 0,032 (sem). Demais: Baseline 0,089 / 0,235 / 0,244 / 0,566; DSPy 0,195 / 0,090 / 0,794 / 0,513; Combined bruto 0,171 / 0,138 | bate |
| 1567 | cinco features da Baseline, com momentum | `configuracao_final.json` → `features.baseline`; `mega_brain/runner.py:25` | 5 ids; `baseline.momentum_preco` | bate |
| 1569 | BAB não significativo, com regime | `resultado.csv`, estendido/total/com/liquido | t: −0,17; +0,12; −0,05; −0,52 (Ibovespa −0,66) | bate |
| 1569 | α seguem não significativos | idem | t: −0,69; +0,36; +0,64; −1,03 | bate no total (ver B3) |
| 1569 | IML Ibovespa (−0,11; −2,15) | idem, ibovespa/estendido | −0,1084; −2,1510 | bate |
| 1569 | IML BL sem views (−0,17; −2,29) | idem, referencia/com/liquido | −0,1725; −2,2948 | bate |
| 1569 | IML Baseline (−0,20; −2,91) | idem, baseline/com/liquido | −0,1954; −2,9058 | bate |
| 1569 | nenhum α positivo significativo | `resultado.csv` inteiro | structured = referência, sem regime, bruto, estendido: +0,168; t = 2,11; p = 0,035 | **diverge (A1)** |


---

## 4. Promessas de "retomado nas limitações" (Parte 3, item 5)

São nove. A Conclusão atual não cumpre nenhuma de forma explícita (ela será reescrita).

| # | Linha | Seção | Trecho | Assunto a retomar |
|---|---|---|---|---|
| 1 | 785 | 4.2 Fundamentação | `o que é retomado nas limitações do estudo` | Não enviar dados ao modelo de linguagem reduz, mas não elimina, o risco do conhecimento prévio do modelo |
| 2 | 931 | 4.4 Features | `Sharpe na dos décimos ou unidades, ponto retomado nas limitações do trabalho` | A nota (IC médio + Sharpe) é ordenada quase só pelo Sharpe, por diferença de escala |
| 3 | 979 | 4.4 Features | `Esse ponto é retomado nas limitações do trabalho.` | O modelo de linguagem conhece os acontecimentos macroeconômicos posteriores a 2021, e as features de maior nota usam termos macro |
| 4 | 1000 | 4.5 Previsão | `mas não tem limite de meses, ponto retomado nas limitações do trabalho` | Preenchimento de features nulas com o último valor, sem limite de meses |
| 5 | 1004 | 4.5 Previsão | `O ponto é retomado nas limitações do trabalho.` | A regra de treino (early stopping e 10 sementes) foi mudada depois de observar a versão anterior na janela de avaliação |
| 6 | 1090 | 4.6 Regimes | `eventos já observados, ponto retomado nas limitações do trabalho` | As transformações das entradas do regime foram escolhidas olhando um episódio conhecido (Covid-19), o que funciona como supervisão |
| 7 | 1204 | 4.7 Alocação | `custos envolvidos, ponto retomado nas limitações do trabalho` | Custo de transação fixo de 20 bps, sem dados intradiários de bid e ask |
| 8 | 1352 | 5.2.2 Previsões | `ponto retomado nas limitações do estudo` | O IC de validação, fixado antes da avaliação, pode descartar um sinal que só aparece depois (Structured em 2025–2026) |
| 9 | 1414 | 5.2.3 Regimes | `este ponto é retomado nas limitações do trabalho` | O regime é dominado pelo VIX e capta estresse global, não o doméstico (2015–2016) |

Equivalentes que não apontam para as limitações:
- `efeito retomado na análise do regime sobre as carteiras` (5.2.3): cumprido em 5.2.6 ("a carteira mais defensiva deixa de capturar parte das recuperações"). Ver C-03.
- `são reportados no Apêndice~B` (4.5): os resultados das versões anteriores; o apêndice não existe.
- `estão no Apêndice~A` (2.4 e 4.4): prompts, base de conhecimento e glossário; o apêndice não existe.

Limitações que o texto declara sem prometer retomar, e que a Conclusão pode querer reunir: testes em um único sistema operacional (3.6); grade de hiperparâmetros menor nas redes (4.5); viés de seleção das features na descoberta (4.4); estresse da avaliação concentrado em 2022 (5.2.3 e 5.2.6); subperíodo de 17 meses curto para a correção de Newey-West (5.2.2). O `analises/README.md` reserva para as limitações a fração de meses com Trends igual a zero (`analises/trends_zeros/`), que o texto não cita.

---

## 5. Não verificado

**Compilação.** Não há TeX instalado (xelatex, lualatex, latexmk e tectonic ausentes). Não conferi avisos reais do log, caixas estouradas nas tabelas, quebras de página nem o `listas.tex` compilado. A Parte 4 foi feita por busca e leitura.

**Figuras.** Não conferi as imagens que o artigo compila: `dash-adda.png` e `Brasão_UFPB.png` não estão no repositório, e as demais estão fora da raiz. A-12 supõe que `relatorio_mensal.png` é a de `saidas/v6/2026-06/`.

**Literatura.** Não conferi nas obras o conteúdo atribuído aos autores: US$ 300 milhões da Greenwich Associates; corte de US$ 5 de Da, Engelberg e Gao; δ = 2,5 e a convenção de Ω em He e Litterman; "assim como em Idzorek (2007)" (o comentário do código cita Idzorek, 2005); dez sementes em Gu, Kelly e Xiu; 26% e 58% em McLean e Pontiff; o algoritmo de Goodfellow et al. Conferi só a correspondência entre citação e lista.

**Fatos externos ao repositório.**
- Datas de coleta do Trends de 7 e 21 de julho de 2026: só os nomes dos arquivos as sustentam.
- Que a coleta usou a SerpApi (o padrão do código é outro provedor; inferido dos arquivos de cache).
- Hospedagem dos fatores no Supabase (B-03) e a metodologia de construção dos fatores.
- Custo real da geração por LLM e a causa das sete notas zero da rodada 2 ("falta de crédito" vem de `analises/geracao_llm/resultado.md`; os logs não estão versionados).
- O export da Economatica de 23/11/2026 foi descartado; A-14 é reconstrução pelo snapshot em uso (a composição reconstruída dá 92,8% contra 92,5% do relatório).
- Tempo de simulação do dashboard (B-10).

**Exigiria rodar a esteira (proibido).**
- O efeito de corrigir a covariância do Markowitz (A-01) nas três linhas da tab:carteiras.
- Os valores por semente do drawdown líquido da ablação (B-67) e qualquer semente da ablação.
- Os dez ICs de validação dos modelos não escolhidos, que dependem só de `analises/comparacao_modelos/validacao.csv` (os seis com conferência cruzada batem).
- A decomposição por canal e a sensibilidade com mais casas: só existem com uma casa decimal, então as diferenças em pontos percentuais da seção 5.2.6 podem variar 0,1 na última casa.

**Números sem arquivo de origem no repositório, que bateram em recálculo em memória.** Intensidade de Ledoit-Wolf (0,13 a 0,21; média 0,175); δ implícito (−0,62 a −0,17); colunas de episódio da tab:grade-sjm; 84 = 38 + 46 candidatas invariantes à escala; variabilidade entre rodadas (0,23 e 0,15); redução da amostra das redes; contagem de membros por mês. Vale gravar essas contas em `analises/`.

**Fora do escopo, por instrução.** Resumo, Abstract e Conclusão; português, concordância, ABNT e estilo; os erros de digitação já anotados.

**Sobre o estado do repositório durante a auditoria.** O `artigo.tex` mudou às 11:46 (as listas foram coladas); todos os trechos citados foram revalidados por busca exata na versão de 1.775 linhas. Há arquivos modificados e não commitados que sustentam números do texto (`analises/ablacao/`, `alocacao/backtest.py`, `alocacao/parametros.py`): a auditoria usou a versão do disco. O diff de `alocacao/` só acrescenta as opções de canal do regime e não altera nenhum resultado oficial.
