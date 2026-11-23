import pytest


@pytest.fixture(autouse=True, scope="session")
def _tempos_fora_do_registro_na_sessao(tmp_path_factory):
    """Fixtures de escopo de módulo (ex.: o backtest de test_reproducao_v6) rodam antes
    do monkeypatch por teste abaixo; sem isto elas gravariam no registro real."""
    from relatorio import tempos

    mp = pytest.MonkeyPatch()
    mp.setattr(tempos, "ARQUIVO", tmp_path_factory.mktemp("tempos") / "tempos_execucao.jsonl")
    yield
    mp.undo()


@pytest.fixture(autouse=True)
def _tempos_em_arquivo_temporario(tmp_path, monkeypatch):
    """Os testes não podem sujar o registro real de tempos da esteira."""
    from relatorio import tempos

    monkeypatch.setattr(tempos, "ARQUIVO", tmp_path / "tempos_execucao.jsonl")


@pytest.fixture(autouse=True)
def _restaura_estado_da_configuracao(monkeypatch):
    """`adda.configuracao.aplicar` muda constantes de módulo (snapshots e janelas);
    numa CLI isso vale para o processo, mas nos testes não pode vazar para o próximo."""
    import sys

    from data_extraction import config as data_config
    from mega_brain import painel
    from modelagem import tuning
    from regime import sjm

    alvos = [(painel, "JANELA_DESCOBERTA"), (painel, "JANELA_AVALIACAO"), (painel, "PASTA_ECONOMATICA"),
             (painel, "_SNAPSHOTS"), (data_config, "UNIVERSO_CSV"), (tuning, "JANELA_TUNING"),
             (sjm, "FIM_TREINO"), (sjm, "INICIO_AVALIACAO"), (sjm, "FIM_AVALIACAO")]
    alvos += [(sys.modules[n], "JANELA_DESCOBERTA") for n in ("mega_brain.runner", "mega_brain.validation",
                                                              "mega_brain.dspy_pipeline") if n in sys.modules]
    for modulo, nome in alvos:
        valor = getattr(modulo, nome)
        monkeypatch.setattr(modulo, nome, dict(valor) if isinstance(valor, dict) else valor)
