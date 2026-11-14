# Experimento — varredura sistemática (dispersão, vol. móvel, K=2 vs. K=3)

> Exploração completa, não substitui `regime_final.*`. Contexto: `experimento_dispersao_ibov.md`
> (achado original — dispersão real, mas ruidosa) motivou testar volatilidade móvel da
> dispersão/variações (3, 6 e 12 meses) cruzada com K=2 e K=3. Grade completa em
> `regime/resultados/experimento_cientista_varredura.json`.

## O que parecia promissor no treino (2010-2021)

**janela=3 meses + K=3** separou dois "sabores" de estresse de forma economicamente
plausível: estado de **estresse global** (jul-dez/2011 — rebaixamento dos EUA/crise do euro;
fev/2020-fev/2021 — Covid) e estado de **estresse doméstico** (mar-mai/2016 — pico da votação
do impeachment; out-dez/2018 — eleição presidencial; mar-mai/2021 — crise Petrobras/troca de
CEO). Nenhuma outra combinação testada (janela=6, janela=12, K=2 simples) produziu uma
separação tão limpa nem cobriu tantos episódios conhecidos.

## Por que não adotamos, depois de validar fora da amostra (2022-2024)

- **janela=3, K=2 (λ=0, dominado por `vol_movel_dispersao_ibov`)**: fora da amostra, **não
  identificou nenhuma troca de regime** — ficou 100% no estado calmo o ano inteiro,
  perdendo completamente a crise de 2022 (guerra da Ucrânia + alta de juros). Isso é
  overfitting clássico: parecia ótimo justamente nos episódios que já sabíamos de cor
  (2016, 2018, 2020, 2021), mas falhou no único teste genuinamente "cego" que tínhamos.
- **janela=3, K=3**: capturou 2022 razoavelmente (fev/2022-jan/2023, 12 meses — perto do
  oficial), mas com separação econômica **mais fraca** que o resultado oficial:

  | | Retorno médio Ibovespa/mês | VIX médio |
  |---|---|---|
  | Estado calmo (oficial, 8 features) | +0,75% | 16,1 |
  | Estado estresse (oficial) | **-0,01%** | 26,0 |
  | Estado calmo (janela=3, K=3) | +0,64% | 16,0 |
  | Estado estresse (janela=3, K=3) | +0,27% (ainda positivo!) | 25,4 |

  E o estado "doméstico" (a peça central da história bonita do treino) **nunca aparece** em
  2022-2024 -- a hipótese principal do experimento fica sem nenhum teste real nessa janela.

## Conclusão

Nenhuma das variantes exploradas (dispersão sozinha, vol. móvel em 3 janelas, K=3) superou o
resultado oficial (8 features, K=2, `jump_penalty=5`) na única validação que importa --
fora da amostra. O padrão que se repete: mais features/estados/graus de liberdade produzem
histórias mais bonitas justamente nos episódios que o pesquisador já conhece (checagem de
"faz sentido econômico" vira, sem querer, um alvo indireto de otimização), sem garantia de
que isso generaliza. **Resultado oficial da Etapa 4 mantido sem alteração** --
`regime_final.json`/`.md` continuam sendo o entregável pra Etapa 5.

Fica como aprendizado documentado, não como beco sem saída: a ideia de separar estresse
global de doméstico é boa e pode voltar a fazer sentido com mais dados/mais ocorrências de
teste, ou com uma forma menos "caça ao ajuste perfeito" de escolher hiperparâmetro (ex.:
GIC/BIC formal, ver limitação já registrada em `.claude/etapa_4_status.md`).
