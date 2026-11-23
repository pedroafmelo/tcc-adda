# Rodada de tempo da geração por LLM (23/11/2026)

Gerado à mão a partir de `tempo_rodada.py`, do registro oficial de tempos
(`relatorio/resultados/tempos_execucao.jsonl`, rodada 99) e de `rodada_tempo/`
(manifesto e custos). Mesmo código da esteira, meta de 30 aceitas por rota, teto de 90
tentativas; manifesto, custos e programa compilado gravados à parte (não alimentam nada;
md5 de `manifest_v3.jsonl` e `custos_v3.jsonl` conferidos antes e depois).

| Fase | Tentativas | Aceitas | Rejeitadas (escala / cobertura / outras) | Tempo | Custo |
|---|---|---|---|---|---|
| Geração Structured | 90 (teto) | 16 | 48 / 18 / 8 | 1.292,6 s = 21,5 min (≈ 14 s por tentativa) | US$ 1,32 |
| Compilação MIPRO | — | — | — | 961,6 s = 16,0 min | US$ 2,80 |
| Geração DSPy | 52 | 14 | 24 / 11 / 3 | ≈ 32 min (≈ 37 s por tentativa) | US$ 2,68 |
| **Total** | | | | ≈ 70 min | **US$ 6,79** |

- Structured e MIPRO: tempo do cronômetro. Geração DSPy: dos horários do log (fim do MIPRO às
  13:17:41, última gravação às 13:49:46). A chamada 53 falhou por falta de crédito na API e o
  cronômetro não grava fase interrompida.
- A regra de invariância à escala do Trends (adotada na v5) estava só na validação, não no
  prompt: foi a principal causa de rejeição. As rodadas oficiais (1 e 2) foram geradas antes da
  regra existir, que foi aplicada depois na escolha do Top-10. Depois desta rodada, a regra
  entrou em `mega_brain/knowledge_base/restricoes_tecnicas.md`; `teste_prompt_escala.py` mede o
  efeito.
- Teste 1 (regra no prompt, sem falar dos zeros; `teste_prompt_1/`): 0 de 10 aceitas, as 10 por
  cobertura < 50%, 80 s, ≈ US$ 0,07. Causa: o Trends vale 0 em 50% das linhas do ticker (17% da
  empresa, 26% do setor), e transformações relativas sobre zero dão NaN — a variação percentual do
  ticker cobre 52% das linhas e o z-score de 12 meses, 58%. A regra de escala e a de cobertura
  brigam no ticker; a orientação sobre os zeros (0 → 0 = variação nula, como na feature 125 da
  Baseline) entrou na base de conhecimento depois do teste 1.
- Teste 2 (regra de escala + orientação sobre os zeros; `teste_prompt/`): 9 de 10 aceitas (1
  rejeitada por escala), 227 s, ≈ US$ 0,22. Aceitar mede só a validade técnica: 8 das 9 têm IC
  negativo na descoberta, e a escolha do Top-10 continua sendo por IC + Sharpe.

| Prompt | Tentativas | Aceitas | Principal motivo de rejeição |
|---|---|---|---|
| Sem a regra (rodada de tempo, Structured) | 90 | 16 (18%) | escala (48) |
| Com a regra de escala | 10 | 0 | cobertura (10) |
| Com a regra de escala e a orientação sobre zeros | 10 | 9 (90%) | escala (1) |
- Nesta rodada o MIPRO devolveu o programa sem instrução otimizada (melhor nota = programa
  padrão, 37,25).
