import pytest


@pytest.fixture(autouse=True)
def _tempos_em_arquivo_temporario(tmp_path, monkeypatch):
    """Os testes não podem sujar o registro real de tempos da esteira."""
    from relatorio import tempos

    monkeypatch.setattr(tempos, "ARQUIVO", tmp_path / "tempos_execucao.jsonl")
