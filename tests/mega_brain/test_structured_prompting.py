"""Testes da rota de Structured Prompting (mega_brain/structured_prompting.py).

Nenhum teste aqui chama a API real — o client é sempre um MagicMock, pra não
gastar chamada nem depender de rede.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from mega_brain import structured_prompting


def _resposta_falsa(code: str, justificativa: str) -> SimpleNamespace:
    return SimpleNamespace(
        content=[
            SimpleNamespace(
                type="text",
                text=json.dumps({"code": code, "justificativa": justificativa}),
            )
        ]
    )


def test_construir_prompt_sistema_inclui_as_tres_bases_e_a_instrucao():
    prompt = structured_prompting.construir_prompt_sistema()

    assert "MultiIndex (ativo, data)" in prompt  # schema.md
    assert "In Search of Attention" in prompt  # glossario_economico.md
    assert "compute_feature(panel: pd.DataFrame) -> pd.Series" in prompt  # instrução/restrições


def test_gerar_candidata_parseia_resposta_estruturada():
    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa(
        code="def compute_feature(panel):\n    return panel['preco']",
        justificativa="Momentum de preço.",
    )

    code, justificativa = structured_prompting.gerar_candidata(client, [])

    assert code.startswith("def compute_feature")
    assert justificativa == "Momentum de preço."


def test_gerar_candidata_inclui_justificativas_aceitas_na_mensagem():
    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa("x", "y")

    structured_prompting.gerar_candidata(client, ["Feature A já aceita."])

    kwargs = client.messages.create.call_args.kwargs
    mensagem = kwargs["messages"][0]["content"]
    assert "Feature A já aceita." in mensagem


def test_gerar_candidata_usa_cache_control_e_modelo_certo():
    client = MagicMock()
    client.messages.create.return_value = _resposta_falsa("x", "y")

    structured_prompting.gerar_candidata(client, [])

    kwargs = client.messages.create.call_args.kwargs
    assert kwargs["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert kwargs["model"] == "claude-sonnet-5"
