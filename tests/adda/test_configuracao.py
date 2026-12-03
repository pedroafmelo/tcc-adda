import sys

import pandas as pd
import pytest
import yaml

from adda import configuracao
from adda.configuracao import ErroConfiguracao
from alocacao.parametros import ParametrosAlocacao


def _oficial() -> dict:
    return yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))


def _gravar(tmp_path, dados: dict):
    caminho = tmp_path / "cfg.yaml"
    caminho.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    return caminho


def test_oficial_e_a_v7_com_os_modelos_da_v6():
    cfg, v6 = configuracao.carregar(), configuracao.carregar(configuracao.CONFIG_V6)
    assert cfg.nome == "v7" and cfg.pasta_artefatos.name == "v6" and cfg.oficial and not v6.oficial
    assert cfg.alocacao == ParametrosAlocacao(volatilidade_views="residual")  # só isso muda da v6
    assert v6.nome == "v6" and v6.alocacao == ParametrosAlocacao()  # defaults do código = v6
    assert (cfg.treino, cfg.dados, cfg.avaliacao) == (v6.treino, v6.dados, v6.avaliacao)
    assert configuracao.hash_treino_dados(cfg) == configuracao.hash_treino_dados(v6)  # vale para artefatos/v6
    assert cfg.configuracao == "combined" and cfg.com_regime is True
    assert cfg.treino["janela_avaliacao"] == ("2022-01-01", "2026-05-31")
    assert cfg.treino["janela_selecao"] == ("2016-01-01", "2021-12-31")
    assert cfg.treino["janela_descoberta"] == ("2019-01-01", "2021-12-31")


def test_volatilidade_views_aceita_residual_e_e_opcional(tmp_path):
    dados = _oficial()
    dados["alocacao"]["volatilidade_views"] = "residual"
    assert configuracao.carregar(_gravar(tmp_path, dados)).alocacao.volatilidade_views == "residual"
    del dados["alocacao"]["volatilidade_views"]  # YAML anterior ao campo: total, o que valia quando ele foi escrito
    assert configuracao.carregar(_gravar(tmp_path, dados)).alocacao.volatilidade_views == "total"


def test_janelas_oficiais_iguais_as_do_codigo():
    from mega_brain import painel
    from modelagem import tuning
    from regime import sjm

    cfg = configuracao.carregar()
    assert cfg.treino["janela_avaliacao"] == painel.JANELA_AVALIACAO
    assert cfg.treino["janela_descoberta"] == painel.JANELA_DESCOBERTA
    assert cfg.treino["janela_selecao"] == tuning.JANELA_TUNING
    assert cfg.treino["fim_treino_sjm"] == sjm.FIM_TREINO


@pytest.mark.parametrize(
    "bloco, campo, valor",
    [
        ("alocacao", "tau", -0.1),
        ("alocacao", "tau", 0),
        ("alocacao", "teto_por_ativo", 0),
        ("alocacao", "teto_por_ativo", 1.5),
        ("alocacao", "g_regime", 0.5),
        ("alocacao", "g_regime", 11),
        ("alocacao", "custo_por_perna", -0.01),
        ("alocacao", "custo_por_perna", 0.05),
        ("alocacao", "delta_contingencia", 0),
        ("alocacao", "historico_minimo_meses", 6),
        ("alocacao", "volume_minimo", -1),
        ("alocacao", "tau", "abc"),
        ("alocacao", "tau", float("nan")),
        ("alocacao", "volume_minimo", float("inf")),
        ("alocacao", "configuracao", "xyz"),
        ("alocacao", "com_regime", "sim"),
        ("alocacao", "volatilidade_views", "idiossincratica"),
        ("treino", "janela_selecao", ["2016-01-01", "2022-06-30"]),
        ("treino", "janela_descoberta", ["2019-01-01", "2022-03-31"]),
        ("treino", "janela_avaliacao", ["2026-05-31", "2022-01-01"]),
        ("treino", "inicio_holdout", "2027-01-01"),
        ("treino", "fim_treino_sjm", "2023-01-01"),
        ("dados", "trends", "trends_1999-01-01.parquet"),
        ("avaliacao", "estrategias", ["bl", "nao_existe"]),
    ],
)
def test_trava_rejeita(tmp_path, bloco, campo, valor):
    dados = _oficial()
    dados[bloco][campo] = valor
    with pytest.raises(ErroConfiguracao, match=campo):
        configuracao.carregar(_gravar(tmp_path, dados))


def test_lista_todos_os_erros_de_uma_vez(tmp_path):
    dados = _oficial()
    dados["alocacao"]["tau"] = -1
    dados["alocacao"]["teto_por_ativo"] = 2
    with pytest.raises(ErroConfiguracao) as erro:
        configuracao.carregar(_gravar(tmp_path, dados))
    assert "tau" in str(erro.value) and "teto_por_ativo" in str(erro.value)


@pytest.mark.parametrize("campo, valor", [("nome", "../v6"), ("nome", ".."), ("nome", ".oculto"), ("artefatos", "..")])
def test_nome_invalido(tmp_path, campo, valor):
    dados = _oficial()
    dados[campo] = valor
    with pytest.raises(ErroConfiguracao, match=campo):
        configuracao.carregar(_gravar(tmp_path, dados))


def test_snapshot_macro_incompleto(tmp_path, monkeypatch):
    """Sufixo macro com só algumas séries (ex.: PTAX falhou no update-data) é recusado já no YAML."""
    pasta = tmp_path / "macro"
    pasta.mkdir(parents=True)
    pd.DataFrame({"a": [1]}).to_parquet(pasta / "cdi_2026-12-05.parquet")
    monkeypatch.setattr(configuracao, "DATA_RAW", tmp_path)
    monkeypatch.setattr(configuracao, "RAIZ", tmp_path)
    dados = _oficial()
    dados["dados"]["macro"] = "2026-12-05"
    with pytest.raises(ErroConfiguracao, match="usd_brl_ptax_2026-12-05"):
        configuracao.carregar(_gravar(tmp_path, dados))


def test_hash_muda_so_com_treino_ou_dados(tmp_path):
    base = configuracao.hash_treino_dados(configuracao.carregar())
    dados = _oficial()
    dados["alocacao"]["tau"] = 0.1
    dados["treino"]["inicio_holdout"] = "2024-01-01"
    assert configuracao.hash_treino_dados(configuracao.carregar(_gravar(tmp_path, dados))) == base
    dados["treino"]["janela_avaliacao"] = ["2022-01-01", "2026-07-31"]
    assert configuracao.hash_treino_dados(configuracao.carregar(_gravar(tmp_path, dados))) != base


def test_aplicar_janelas_propaga(tmp_path, monkeypatch):
    from mega_brain import painel, validation
    from modelagem import tuning
    from regime import sjm

    for modulo, nome in ((painel, "JANELA_DESCOBERTA"), (painel, "JANELA_AVALIACAO"), (validation, "JANELA_DESCOBERTA"),
                         (tuning, "JANELA_TUNING"), (sjm, "FIM_TREINO"), (sjm, "INICIO_AVALIACAO"), (sjm, "FIM_AVALIACAO")):
        monkeypatch.setattr(modulo, nome, getattr(modulo, nome))  # restaura no fim
    dados = _oficial()
    dados["treino"]["janela_descoberta"] = ["2018-01-01", "2020-12-31"]
    dados["treino"]["janela_selecao"] = ["2015-01-01", "2020-12-31"]
    dados["treino"]["janela_avaliacao"] = ["2021-01-01", "2026-07-31"]
    dados["treino"]["fim_treino_sjm"] = "2020-12-01"
    dados["treino"]["inicio_holdout"] = "2025-01-01"
    cfg = configuracao.carregar(_gravar(tmp_path, dados))
    configuracao.aplicar_janelas(cfg)
    assert painel.JANELA_DESCOBERTA == validation.JANELA_DESCOBERTA == ("2018-01-01", "2020-12-31")
    assert painel.JANELA_AVALIACAO == ("2021-01-01", "2026-07-31")
    assert tuning.JANELA_TUNING == ("2015-01-01", "2020-12-31")
    assert (sjm.FIM_TREINO, sjm.INICIO_AVALIACAO, sjm.FIM_AVALIACAO) == ("2020-12-01", "2021-01-01", "2026-07-01")
    for nome in ("mega_brain.runner", "mega_brain.dspy_pipeline"):
        if nome in sys.modules:
            assert sys.modules[nome].JANELA_DESCOBERTA == ("2018-01-01", "2020-12-31")


def test_aplicar_oficial_nao_muda_nada(monkeypatch):
    from mega_brain import painel
    from modelagem import tuning
    from regime import sjm

    antes = (painel.JANELA_DESCOBERTA, painel.JANELA_AVALIACAO, tuning.JANELA_TUNING, sjm.FIM_TREINO,
             sjm.INICIO_AVALIACAO, sjm.FIM_AVALIACAO)
    from data_extraction import config as data_config

    monkeypatch.setattr(painel, "_SNAPSHOTS", {})
    monkeypatch.setattr(painel, "PASTA_ECONOMATICA", painel.PASTA_ECONOMATICA)
    monkeypatch.setattr(data_config, "UNIVERSO_CSV", data_config.UNIVERSO_CSV)
    universo_antes = data_config.UNIVERSO_CSV
    configuracao.aplicar(configuracao.carregar())
    assert data_config.UNIVERSO_CSV == universo_antes
    depois = (painel.JANELA_DESCOBERTA, painel.JANELA_AVALIACAO, tuning.JANELA_TUNING, sjm.FIM_TREINO,
              sjm.INICIO_AVALIACAO, sjm.FIM_AVALIACAO)
    assert antes == depois


def test_fixar_snapshot_escolhe_o_arquivo_do_yaml(tmp_path, monkeypatch):
    from mega_brain import painel

    pasta = tmp_path / "trends"
    pasta.mkdir()
    for nome in ("trends_2026-01-01.parquet", "trends_2026-12-01.parquet"):
        pd.DataFrame({"a": [1]}).to_parquet(pasta / nome)
    monkeypatch.setattr(painel, "_SNAPSHOTS", {})
    assert painel._ultimo_arquivo(pasta, "trends_*.parquet").name == "trends_2026-12-01.parquet"
    painel._SNAPSHOTS["trends"] = "trends_2026-01-01.parquet"
    assert painel._ultimo_arquivo(pasta, "trends_*.parquet").name == "trends_2026-01-01.parquet"
    macro = tmp_path / "macro"
    macro.mkdir()
    pd.DataFrame({"a": [1]}).to_parquet(macro / "cdi_2026-01-01.parquet")
    painel._SNAPSHOTS["macro"] = "2026-01-01"
    assert painel._ultimo_arquivo(macro, "cdi_*.parquet").name == "cdi_2026-01-01.parquet"
    painel._SNAPSHOTS["macro"] = "2030-01-01"
    with pytest.raises(FileNotFoundError, match="snapshot fixado"):
        painel._ultimo_arquivo(macro, "cdi_*.parquet")


def test_hash_muda_quando_o_conteudo_do_arquivo_muda(tmp_path, monkeypatch):
    """Arquivo sobrescrito no lugar (mesmo nome) também invalida os artefatos."""
    arquivo = tmp_path / "data" / "x.parquet"
    arquivo.parent.mkdir()
    arquivo.write_bytes(b"versao 1")
    cfg = configuracao.carregar()
    monkeypatch.setattr(configuracao, "RAIZ", tmp_path)
    monkeypatch.setattr(configuracao, "arquivos_dados", lambda dados: [arquivo])
    antes = configuracao.hash_treino_dados(cfg)
    arquivo.write_bytes(b"versao 2")
    assert configuracao.hash_treino_dados(cfg) != antes
