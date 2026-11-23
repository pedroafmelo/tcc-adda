import pytest


@pytest.fixture(autouse=True)
def _cli_nao_grava_tempos_em_saidas(monkeypatch):
    """A CLI aponta o cronômetro para saidas/<nome>/; nos testes ele fica no tmp do conftest raiz."""
    from adda import __main__ as cli

    monkeypatch.setattr(cli, "_redirecionar_tempos", lambda cfg: None)
