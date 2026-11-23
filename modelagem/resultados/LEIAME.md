# modelagem/resultados

- **Atual (configuração congelada; v6 desde 2026-11-22):** `configuracao_final.json` — features (Top-10 por
  rota, manifest v3), modelo e hiperparâmetros por configuração, IC de validação, melhor árvore e
  tipo de view. É o que `alocacao/previsoes_finais.py` e `run_backtest.py` leem. Desde a v5, só
  entram features invariantes à escala do SVI (`validation.checar_invariancia_escala`).
- **v6 (2026-11-22, oficial):** o `configuracao_final.json` atual traz o bloco `protocolo` (alvo z do mês,
  early stopping, seleção com 3 sementes + repontuação com 10, ensemble de 10); spec
  `docs/superpowers/specs/2026-11-22-v6-metodo-redes-design.md`. E* de cada treino com early stopping:
  `epocas_early_stopping_v6.jsonl` (config, modelo, etapa, semente, ano de teste, hiperparâmetros).
- **v5 (configuração inicial do TCC):** `configuracao_final_v5.json` (sem `protocolo`: alvo cru, 1 semente).
- **v4 (antes da regra de invariância ao SVI):** `configuracao_final_v4.json`; o relatório do
  Top-10 correspondente é `mega_brain/candidates/consolidacao_v3_v4.md`.
- **Histórico (antes de 2026-11-21, não usar nos resultados do TCC):** `comparacao_final.md`,
  `resultados_avaliacao.json`, `resultados_avaliacao_restrito.json`, `tuning_baseline_structured.json`
  — gerados com o alvo proxy (média do universo), universo de 143 tickers, janela 2022–2024 e
  escolha de modelos olhando a janela de avaliação. Mantidos só para rastreabilidade.
