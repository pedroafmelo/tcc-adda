# v6 — configuração FINAL (oficial)

Mesmas features da v5; muda o método de treino e de seleção dos modelos, decidido antes de rodar
(spec `docs/superpowers/specs/2026-11-22-v6-metodo-redes-design.md`) e depois de ver a v5 em 2022+
(declarado nas limitações). Motivação: `analises/estabilidade_modelos/`.

- Alvo de treino em z-score dentro do mês (todas as famílias); avaliação e carteira no alvo real.
- Redes: early stopping (até 100 épocas, paciência 5, validação interna = últimos 24 meses do treino),
  retreino pelo mesmo número de passos; grade de 12 pontos (sem épocas).
- Seleção: grade pontuada com a média de 3 sementes; melhor ponto de cada família repontuado com o
  ensemble de 10, que decide a família e dá o IC de calibração das views.
- Previsão final = ensemble de 10 sementes. A v6 é a oficial qualquer que fosse o resultado.
- Seleção cronometrada em `relatorio/resultados/tempos_execucao.jsonl` (`tuning` + `repontuacao`);
  log em `selecao.log`. `configuracao_final.json` = cópia da configuração usada; v5 em `../v5_rede_calibrada/`.
