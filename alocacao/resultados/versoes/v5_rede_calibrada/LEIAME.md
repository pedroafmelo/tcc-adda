# v5 — configuração FINAL (congelada)

Igual à v4 (redes com treino corrigido, views calibradas de Grinold & Kahn, Black-Litterman
corrigido), com uma única mudança de método decidida ANTES de rodar: só entram features
invariantes à escala do Google Trends (`mega_brain/validation.checar_invariancia_escala`). O
Google divide cada termo pelo pico da janela da coleta (constante que depende do futuro); uma
feature que muda quando o Trends de um termo é multiplicado por uma constante usa o nível do
SVI e sai (pedido do orientador, tarefa #78).

- Top-10 refeito do MESMO pool de 120 candidatas, seguindo o ranking: saíram 18, 26, 86
  (Structured) e 106 (DSPy); entraram 79, 81, 69 e 36. Nenhum código de LLM editado à mão.
- Baseline: "atenção bruta" (nível do Trends do ticker, id 4) trocada pela variação percentual
  mensal do Trends do ticker (id 125; 0 → 0 = variação nula).
- Seleção de modelo refeita com a mesma regra (só dados ≤ 2021), em 52 min.
- `configuracao_final.json` = cópia da configuração usada; v4 em `../v4_rede_calibrada/`.
