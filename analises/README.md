# Análises de reprodução e diagnóstico

Scripts que geram números citados no TCC e que não fazem parte da esteira (a esteira fica em
`mega_brain/`, `modelagem/`, `regime/` e `alocacao/`; as ablações ficam em `ablacao/`, aqui dentro). Cada pasta tem o script e a saída
que ele gera. Rodar da raiz: `uv run python -m analises.<pasta>.rodar`. Logs ficam fora do git.

| Pasta | O que mede | Onde entra no TCC | Resultado |
|---|---|---|---|
| `estabilidade_modelos/` | Instabilidade das redes da v5 entre sementes: bug ou sinal fraco (`rodar.py`, `causa_raiz.py`, `pre_teste_v6.py`) | Desenvolvimento — motivação da v6 | Redes de 10 épocas quase sem treino (corr. entre sementes 0,01; RF 0,91) e seleção com 1 semente. Com a rede treinando, IC de validação ≤ 0. 13 de 20 features da Combined com sinal oposto em 2010–2018. |
| `comparacao_modelos/` | IC e t de Newey-West dos 16 modelos na validação (amostra própria e comum) e dos 4 escolhidos na avaliação | Desenvolvimento (resultados da modelagem) e Avaliação | v6: nenhum IC significativo a 5% na avaliação; o maior é o da Baseline, +0,0447 (t = 1,68). `v4/` = rodada anterior. |
| `atribuicao/` | Atribuição de performance: retorno total e retorno ativo das views (carteira − BL sem views) em Carhart e estendido (+ IML, BAB), bruto e líquido | Avaliação — objetivo específico 4 | Carteiras inteiras = mercado (β 1,04–1,13; R² 0,91–0,98), nenhum α significativo. Retorno ativo: Baseline = momentum (β WML +0,09, t 3,42; α líq. −0,18% a.m.); Combined α líq. −0,31% a.m. (t −2,33). |
| `trends_zeros/` | Fração de ativos-mês com Trends = 0, por coluna e período, no painel e nos membros | Conclusão — limitações | Ticker zero em 45% dos membros-mês em 2010–18, 14% na descoberta e 10% na avaliação: histórico de treino com sinal mais ralo. |
| `svi_nivel/` | Features que dependem do nível do SVI do Google Trends (#78) | Desenvolvimento — features (regra da v5) | 5 de 25 features dependiam do nível; desde a v5 só entram features invariantes à escala. `diagnostico_v5.py` mede o efeito da regra. |
| `geracao_llm/` | Tentativas, rejeições, chamadas e custo da geração de features (#61) | Desenvolvimento — features; Avaliação operacional | 138 tentativas, 120 aceitas, 204 chamadas, ≈ US$ 12 (subestimado). Rodada de tempo (`tempo_rodada.md`): Structured 21,5 min / 90 tentativas, MIPRO 16 min, DSPy ≈ 32 min / 52 tentativas, US$ 6,79. |
| `prompts_apendice/` | Base de conhecimento, prompt da Structured e instruções escolhidas pelo MIPRO (#61 #106) | Apêndice | — |
| `anonimizacao/` | Tickers, nomes de empresa ou datas no código das candidatas (#121) | Desenvolvimento — controle de viés | 0 ocorrências nas 125 candidatas. |
| `defasagens/` | Defasagens de divulgação dos dados (#92) | Desenvolvimento — ELT | Balanços: mediana de 41 dias; 13,7% pela contingência de 90 dias. |
| `adf_kpss/` | Estacionariedade das entradas do regime (#202) | Desenvolvimento — regimes | VIX e IPCA estacionários (ADF p < 0,001; KPSS p ≥ 0,10); ΔCDI inconclusiva. |
| `regime_k3/` | Regime com K = 3 (#208) | Desenvolvimento — regimes | K = 3 separa calmo / intermediário / estresse; o oficial segue K = 2. |
| `carteiras/` | Retorno anualizado (taxa composta), vol. e drawdown sobre o líquido, janela toda e 2025–26; figuras de acumulado e drawdown | Avaliação | Baseline com regime: 10,8% a.a. líquido, vol. 16,4%; Ibovespa 10,2% a.a. Drawdown líquido até 1,7 p.p. mais fundo que o bruto. Markowitz refeito em 27/11 com a Σ do Black-Litterman (antes, covariância par a par sem correção). |
| `sensibilidade/` | BL com regime variando g, teto e custo, um por vez | Avaliação — robustez | Combined melhora com g maior (+23% em g = 1 a +38% em g = 4) e zera com 100 bps; Baseline é melhor sem regime; teto de 10% perto do melhor. |
| `regime_descricao/` | Grade de λ, Ibovespa e S&P 500 por estado, correlação com o VIX, figuras do regime e de outras configurações do SJM | Desenvolvimento — regimes | λ = 5 não é o de maior separação (escolha por episódios). Depois de um mês de estresse o Ibovespa rende mais, com mais volatilidade. ΔVIX × S&P −0,8; × Ibovespa −0,24 na avaliação. |
| `features_pool/` | Pool das 120 candidatas e Top-10 por tipo de dado; exemplo do Top-10 de cada rota | Desenvolvimento — features | Pool: 78 de 120 combinam Trends com outra fonte; Top-10: 13 de 20. |
| `estudo_caso/` | Carteira de set/2022 (estresse) com o PDF do allocate e Q − Π | Avaliação — estudo de caso | No estresse o regime muda metade da carteira; as views, 11,5%. |
| `tempos_etapas/` | Tempo de cada etapa, da extração à alocação (CLI medida de ponta a ponta, amostra do Trends, registro da pesquisa) | Avaliação operacional | Ciclo mensal: 49 s de máquina + ≈ 41 min de coleta do Trends; treino anual 2 min; retreino reproduz a v6. A conferência recusou o export de 23/11 (sem o setor financeiro). |
| `covariancia_delta/` | Intensidade de Ledoit-Wolf, δ implícito, universo investível e autovalores negativos da correlação par a par, mês a mês | Desenvolvimento — alocação | a_t de 0,13 a 0,21 (média 0,175); δ implícito de −0,62 a −0,17, negativo nos 53 meses; projeção acionada nos 53 meses (11 a 18 autovalores abaixo do piso). |
| `features_escala/` | Candidatas que passam na regra de escala do Trends e variabilidade entre rodadas com o recorte do texto | Desenvolvimento e Avaliação — features | 84 de 120 passam (38 Structured, 46 DSPy); 36 excluídas, todas com Trends. Similaridade entre rodadas: 0,23 (Structured) e 0,15 (DSPy). |
| `amostra_modelos/` | Membros do índice por mês, descarte por feature incompleta, redução da amostra das redes por bloco e ativos efetivos por mês | Desenvolvimento — previsão | Membros: 58 a 93, mediana 70. Descarte: 9% (Baseline) e 39% (demais). Na validação, 41 a 45 ativos por mês nas configurações de LLM. |
| `regime_descricao/episodios.py` | Meses em estresse por episódio (2011, Covid, 2012–2019) e na avaliação, para cada λ com κ² = 4 | Avaliação — regimes (tab. da grade) | λ = 5: 5 de 6, 13 de 13, 0 de 96 e 10 de 53. Saída em `regime_descricao/tabelas/grade_episodios.md`. |
| `auditoria/` | Auditoria de consistência código × texto de 27/11/2026 (`relatorio.md`) e listas pré-textuais (`listas.tex`) | Revisão do texto | 18 achados críticos, 71 imprecisões e 17 de referência cruzada; ver o relatório. |

`insumos_complemento.md` junta os números dessas seis pastas, com a origem de cada um, para a escrita.

Verificações sem pasta própria (no código da esteira, com teste):

- Filtro de redundância só com dados até 2021 (`mega_brain/validation.recorte_redundancia`).
- δ de contingência do Black-Litterman: usado em 53 de 53 meses (o δ implícito sai negativo, CDI > Ibovespa) e vale 2,5.
