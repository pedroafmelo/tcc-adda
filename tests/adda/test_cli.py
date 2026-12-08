"""CLI `python -m adda`: ajuda de cada comando, erro de configuração vira mensagem
(código 2) e as recusas que protegem a configuração oficial."""

from __future__ import annotations

import pytest
import yaml

from adda import __main__ as cli
from adda import configuracao

COMANDOS = ["train", "regime", "backtest", "allocate", "select", "features", "ablate", "update-data", "dashboard"]


@pytest.mark.parametrize("comando", COMANDOS)
def test_ajuda_de_cada_comando(comando, capsys):
    with pytest.raises(SystemExit) as saida:
        cli.main([comando, "--help"])
    assert saida.value.code == 0
    assert "usage" in capsys.readouterr().out


@pytest.mark.parametrize("antes", [True, False], ids=["config_antes_do_comando", "config_depois_do_comando"])
def test_yaml_invalido_vira_mensagem(antes, tmp_path, capsys):
    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    dados["alocacao"]["tau"] = -1
    caminho = tmp_path / "ruim.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    argv = ["--config", str(caminho), "backtest"] if antes else ["backtest", "--config", str(caminho)]
    assert cli.main(argv) == 2
    assert "alocacao.tau = -1: fora da faixa (0, 1]" in capsys.readouterr().err


def test_train_nao_sobrescreve_sem_pedir(capsys):
    assert cli.main(["--config", str(configuracao.CONFIG_V6), "train"]) == 2  # artefatos/v6 já existe
    assert "--sobrescrever" in capsys.readouterr().err


@pytest.mark.parametrize("comando", [["train", "--sobrescrever"], ["regime", "--sobrescrever"]])
def test_oficial_v7_nao_refaz_os_artefatos_da_v6(comando, capsys):
    assert cli.main(comando) == 2  # a v7 usa artefatos/v6, que só config/v6.yaml pode gerar
    assert "só podem ser gerados com config/v6.yaml" in capsys.readouterr().err


@pytest.mark.parametrize("comando", [["select"], ["features", "--confirmar"]])
def test_fases_de_pesquisa_recusam_a_v6(comando, capsys, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert cli.main(comando) == 2
    assert "oficial congelada" in capsys.readouterr().err


def test_features_exige_confirmacao(tmp_path, capsys, monkeypatch):
    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    dados["nome"] = "teste_features"
    del dados["artefatos"]  # a oficial (v7) usa os modelos da v6
    caminho = tmp_path / "meu.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert cli.main(["--config", str(caminho), "features"]) == 2
    assert "--confirmar" in capsys.readouterr().err


def test_backtest_com_outro_nome_sem_artefatos_manda_treinar(tmp_path, capsys):
    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    dados["nome"] = "nao_treinado"
    del dados["artefatos"]  # a oficial (v7) usa os modelos da v6
    caminho = tmp_path / "meu.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    assert cli.main(["--config", str(caminho), "backtest"]) == 2
    assert "adda train" in capsys.readouterr().err


def test_backtest_com_treino_diferente_dos_artefatos_manda_retreinar(tmp_path, capsys):
    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    dados["treino"]["janela_avaliacao"] = ["2022-01-01", "2026-06-30"]  # mesmos artefatos (v6), treino diferente
    caminho = tmp_path / "meu.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    assert cli.main(["--config", str(caminho), "allocate", "--mes", "2026-06"]) == 2
    assert "outros `treino`/`dados`" in capsys.readouterr().err


def test_pesos_csv_distingue_bl_com_e_sem_views():
    import pandas as pd

    from adda import backtest

    pesos = pd.DataFrame({"A": [0.6, 0.5], "B": [0.4, 0.5]}, index=pd.date_range("2022-01-01", periods=2, freq="MS"))
    tabela = backtest.pesos_longos({"bl": {"combined_com_regime": pesos}, "bl_sem_views": {"combined_com_regime": pesos},
                                    "min_risk": {"min_risk": pesos}})
    assert set(tabela["estrategia"]) == {"combined_com_regime", "combined_com_regime_sem_views", "min_risk"}
    assert not tabela.duplicated(["estrategia", "data", "ativo"]).any()
    assert tabela.groupby(["estrategia", "data"])["peso"].sum().eq(1.0).all()
