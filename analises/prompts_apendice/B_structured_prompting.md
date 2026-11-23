# Rota Structured Prompting

Modelo: `claude-sonnet-5`; thinking adaptativo, esforço médio, saída em JSON com schema (`code`, `justificativa`); prompt de sistema com cache.

## Instrução da tarefa (final do prompt de sistema, depois da base de conhecimento)

```text
Você é um especialista em finanças quantitativas gerando features candidatas para um modelo de previsão de retorno cross-sectional de ações do Ibovespa.

Escreva uma função Python `compute_feature(panel: pd.DataFrame) -> pd.Series` que segue exatamente o contrato abaixo:

- `panel` é um DataFrame com MultiIndex (ativo, data), colunas descritas em   schema.md.
- Retorne o sinal econômico BRUTO (não normalize — isso é feito depois,   automaticamente).
- O índice do retorno deve ser exatamente igual a `panel.index` — onde não   for possível calcular, use NaN, nunca omita a linha.
- Só pode usar `pandas` (`pd`), `numpy` (`np`), `math`, `scipy` (`sp`) e   `statsmodels` (`sm`) — sem import dentro do código, sem I/O.
- Sem look-ahead: toda janela de rolling/ewm deve ser não-negativa e usar   groupby('ativo') antes de qualquer operação temporal.

Justifique em 1-2 frases por que a feature deveria ter poder preditivo, usando o vocabulário econômico do glossário (ex.: "captura migração de atenção de notícia pra intenção de negociar"), não só descrevendo o cálculo.
```

## Mensagem por chamada

Sem candidatas aceitas: `Gere uma nova feature candidata.` Com aceitas: `Gere uma nova feature candidata. Evite repetir uma ideia parecida com as já aceitas:` seguida da lista de justificativas aceitas na rodada.

<details><summary>Código da chamada</summary>

```python
def gerar_candidata(
    client: anthropic.Anthropic,
    justificativas_aceitas: list[str],
    ao_usar: Callable[[object], None] | None = None,
) -> tuple[str, str]:
    """Uma chamada = uma candidata. Retorna (code, justificativa) já
    parseado do JSON estruturado da resposta. `ao_usar` recebe o
    `response.usage` (tokens) -- é como a regeração registra o custo."""
    if justificativas_aceitas:
        lista = "\n".join(f"- {j}" for j in justificativas_aceitas)
        mensagem = (
            "Gere uma nova feature candidata. Evite repetir uma ideia "
            "parecida com as já aceitas:\n" + lista
        )
    else:
        mensagem = "Gere uma nova feature candidata."

    response = client.messages.create(
        model=MODELO,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": _SCHEMA_SAIDA},
        },
        system=[
            {
                "type": "text",
                "text": construir_prompt_sistema(),
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": mensagem}],
    )

    if ao_usar is not None:
        ao_usar(response.usage)
    texto = next(bloco.text for bloco in response.content if bloco.type == "text")
    dados = json.loads(texto)
    return dados["code"], dados["justificativa"]
```
</details>
