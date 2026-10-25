# Glossário econômico — categorias de atenção (ADFS Etapa 2)

Cada categoria de termo de busca do Google Trends tem uma leitura econômica
diferente. Isso importa porque a LLM que gera features precisa saber **por que**
uma categoria seria preditiva, não só que a coluna existe — a justificativa
econômica exigida de cada candidata depende disso.

Base conceitual: atenção de busca como proxy de atenção do investidor de varejo
(linha de pesquisa que segue Da, Engelberg & Gao, "In Search of Attention", 2011 —
volume de busca antecipa comportamento de negociação e retorno de curto prazo,
sobretudo entre investidores menos sofisticados).

## `trends_empresa` — nome da empresa (ex.: "Petrobras")

Busca mais ampla, não necessariamente de quem já é investidor. Captura atenção
gerada por **notícia/evento** (resultado trimestral, escândalo, produto novo,
mudança de CEO) — inclui gente só se informando, não necessariamente decidindo
comprar ou vender. Sinal mais "ruidoso": alta correlação com cobertura de mídia,
correlação mais fraca com intenção de negociar.

## `trends_ticker` — código de negociação (ex.: "PETR4")

Quem busca o ticker literal, em vez do nome da empresa, tipicamente já sabe que é
uma ação e está checando cotação, olhando o home broker, ou pesquisando antes de
uma ordem. É o sinal mais próximo de **intenção de negociação de varejo** entre
as três categorias específicas de ativo — o candidato mais direto pra hipótese
central do projeto (atenção antecipando deslocamento de fluxo).

## `trends_setor` — termo setorial (ex.: "petróleo", "banco")

Não é específico de uma empresa — um pico em "petróleo" pode ser sobre o preço
do barril, geopolítica, ou qualquer empresa do setor, não necessariamente sobre
um ativo em particular. Efeito esperado: **contágio dentro do setor** — atenção
setorial alta pode antecipar movimento correlacionado em todas as ações daquele
subsetor, não um sinal idiossincrático de uma ação específica. Uma feature bem
desenhada aqui provavelmente combina isso com algo que diferencie os ativos
*dentro* do setor (ex.: rank de correlação de retorno com o setor).

## `trends_macro_*` — termos macroeconômicos (Selic, inflação, dólar, crise, recessão, juros)

Não é sobre nenhum ativo — é sobre o **estado geral do humor do investidor de
varejo em relação ao mercado**. Picos costumam vir junto de aversão a risco
("crise", "recessão") ou de decisões de política monetária ("Selic", "juros").
Duas leituras possíveis, e a candidata deveria deixar explícito qual está usando:

1. **Variável de controle**: separar atenção idiossincrática de um ativo/setor de
   atenção que é só reflexo do humor geral do mercado (evita que a feature de
   ticker/setor esteja, na prática, só recapturando um efeito macro-wide).
2. **Sinal de regime**: nível ou variação desses termos como proxy de aversão a
   risco — relevante inclusive pra Etapa 4 (identificação de regime via SJM), não
   só pra geração de features de retorno cross-sectional aqui.

## Interação entre categorias

A comparação entre categorias é, em si, informativa: por exemplo,
`trends_ticker` subindo mais rápido que `trends_empresa` no mesmo mês sugere que
o aumento de atenção está migrando de "notícia" pra "intenção de negociar" — um
padrão que nenhuma das duas colunas sozinha capturaria.
