# Apêndice: construção dos fatores próprios (c8)

Descrito a partir do código que gera os fatores, `src/app/calculating_factors.py` (classe `RiskFactors`) do projeto
Fatores Brasil, no commit 56cb272 (última mudança no arquivo em 02/11/2026, antes do snapshot `fatores_2026-11-21.parquet`
usado no TCC). O código não foi reexecutado aqui. Dados: Economatica (preços diários, volume, valor de mercado mensal,
patrimônio líquido trimestral, Ibovespa) e CDI do SGS/BCB. Comparação com a metodologia do NEFIN
(`reports/NEFIN_methodology.pdf`, no mesmo projeto). Correlações: `rodar.py` (abaixo).

## Elegibilidade (ano t, com dados de t−1)

Igual aos três critérios do NEFIN, mais um:
1. por empresa, só a ação com maior volume negociado em t−1;
2. negociada com volume acima de R$ 500 mil em mais de 80% dos dias de t−1 (contados a partir do primeiro dia com
   volume, para quem estreou no ano);
3. primeira negociação em t−1 antes de dezembro;
4. **a mais que o NEFIN:** patrimônio líquido e valor de mercado positivos no 2º trimestre de t−1.

A lista vale para o ano t inteiro (todos os fatores usam a mesma lista).

## Fatores

Todos os fatores long-short usam tercis (`pd.qcut` em 3 grupos de mesmo tamanho, sobre o ranking com empate desfeito
pela ordem), ponderação igual (média simples dos retornos diários disponíveis no dia) e retorno diário pela variação do
preço de fechamento; fator = tercil 1 − tercil 3, com a ordenação escolhida para que o tercil 1 seja a perna comprada.

| Fator | Ordenação | Pontos de corte e pernas | Ponderação | Rebalanceamento | Diferença em relação ao NEFIN |
|---|---|---|---|---|---|
| Mercado (Mkt-Rf) | todas as elegíveis | — | valor de mercado do mês anterior | mensal (pesos fixos dentro do mês) | NEFIN pondera pelo valor de mercado do dia anterior (rebalanceamento diário) e desconta o swap DI 30 dias; aqui, o CDI diário |
| SMB | valor de mercado em dezembro de t−1 (4º trimestre) | tercis; pequenas − grandes | igual | anual (janeiro) | nenhuma de método |
| HML | book-to-market = PL / valor de mercado, ambos no 2º trimestre (junho) de t−1; só B/M > 0 e finito | tercis; alto − baixo B/M | igual | anual (janeiro) | nenhuma de método (o NEFIN não exige B/M > 0 na elegibilidade) |
| WML | retorno entre o fechamento do mês t−12 e o do mês t−2 (pula t−1) | tercis; vencedoras − perdedoras | igual | mensal | o NEFIN descreve a mesma janela (t−12 a t−2). Diferença de filtro: aqui a ação só entra se também tiver beta de 24 meses e média de iliquidez de 12 meses (os três indicadores mensais são exigidos juntos), o que tira do WML as ações com menos de ~2 anos de histórico |
| IML | média de 12 meses (t−12 a t−1) da iliquidez mensal de Acharya e Pedersen (2005): média diária de \|r\| / (volume em R$ milhões ÷ A_t), com A_t = valor de mercado total no fim do mês anterior ÷ o de jan/2000 | tercis; ilíquidas − líquidas | igual | mensal | mesma medida e janela do NEFIN, com duas diferenças: (i) o código limita a iliquidez mensal a 0,25 (`min(0,25, ·)`), e um dia sem volume leva o mês ao teto, enquanto a forma de Acharya e Pedersen é min(0,25 + 0,30·ILLIQ·P, 30); (ii) o mesmo filtro de histórico do WML |
| BAB | beta de 24 meses (retornos mensais em excesso ao CDI contra o Ibovespa em excesso ao CDI), do mês anterior | tercis; baixo beta − alto beta | igual dentro do tercil; cada perna, em excesso ao CDI diário, dividida pelo beta médio do seu tercil na formação: (R_baixo − rf)/β_baixo − (R_alto − rf)/β_alto | mensal | **o NEFIN não publica BAB** (o arquivo do NEFIN só tem Rm_minus_Rf, SMB, HML, WML, IML e Risk_Free). Versão simplificada de Frazzini e Pedersen (2014): tercis e média simples no lugar da mediana com pesos por posto, e beta por MQO de 24 meses contra o Ibovespa, sem o encolhimento nem a separação entre volatilidade e correlação |

A série final começa quando os seis fatores existem juntos (mar/2010).

Pontos não verificados: se o "fechamento" do feed da Economatica vem ajustado por proventos (o NEFIN usa preço ajustado
por dividendos e desdobramentos); e o texto de metodologia exibido no site do Fatores Brasil, que diverge do código em
dois pontos (diz que o mercado é o Ibovespa e que o beta usa retornos diários de 12 meses). O código é a referência.

## Correlação mensal com o NEFIN

| NEFIN | Período | Meses | Mkt-Rf | SMB | HML | WML | IML |
|---|---|---|---|---|---|---|---|
| cópia local (a da Figura) | 03/2010 a 05/2026 (todo) | 195 | 0,98 | 0,85 | 0,93 | 0,91 | 0,92 |
| cópia local (a da Figura) | 02/2022 a 05/2026 (avaliação) | 52 | 0,99 | 0,63 | 0,90 | 0,93 | 0,94 |
| oficial de 03/12/2026 | 03/2010 a 08/2026 (todo) | 198 | 0,98 | 0,78 | 0,66 | 0,74 | 0,62 |
| oficial de 03/12/2026 | 02/2022 a 06/2026 (avaliação) | 53 | 0,99 | 0,75 | 0,58 | 0,73 | 0,58 |

- O **0,85 é o SMB** (cópia local, período todo): é o menor valor do intervalo "0,85 a 0,98" do texto, cujo máximo é o
  Mkt-Rf (0,98). O texto está certo para a versão do NEFIN usada na Figura.
- **O NEFIN revisou as séries** entre a cópia local e a versão oficial de hoje (o mesmo dia de 2001 tem valores diferentes
  nas duas). Contra a versão atual, as correlações caem para 0,62 a 0,98 (HML 0,66, IML 0,62). Se o texto citar a versão
  atual, o intervalo muda.
- BAB: sem equivalente no NEFIN, sem correlação.
