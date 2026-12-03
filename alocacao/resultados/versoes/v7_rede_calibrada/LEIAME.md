# v7 — configuração FINAL (oficial)

v6 com a volatilidade RESIDUAL nas views de Grinold e Kahn (2000): Q = Π + IC · ω · z, com ω o
desvio-padrão do resíduo da regressão do retorno do ativo no do Ibovespa, no mesmo histórico
expansivo de Σ (`alocacao.covariancia.volatilidade_residual`). Na v6, ω era a volatilidade total
(raiz da diagonal de Σ); o livro usa a residual. Decidida em 2026-12-03, depois de ver o resultado
da residual na análise de sensibilidade (declarado no Apêndice B do artigo).

- Mesmos modelos, features, IC de validação e regime da v6 (`artefatos/v6`, nada retreinado):
  `config/v7.yaml` = `config/v6.yaml` + `artefatos: v6` + `volatilidade_views: residual`.
- `comparacao_run_backtest.json` = `saidas/v7/backtest/comparacao_run_backtest.json` do
  `uv run python -m adda backtest` (tests/test_reproducao_v7.py); `configuracao_final.json` = cópia
  da v6 (mesma seleção). v6 em `../v6_rede_calibrada/`.
