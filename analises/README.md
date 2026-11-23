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

Verificações sem pasta própria (no código da esteira, com teste):

- Filtro de redundância só com dados até 2021 (`mega_brain/validation.recorte_redundancia`).
- δ de contingência do Black-Litterman: usado em 53 de 53 meses (o δ implícito sai negativo, CDI > Ibovespa) e vale 2,5.
