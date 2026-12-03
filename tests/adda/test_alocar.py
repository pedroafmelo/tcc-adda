"""`adda allocate` com os dados e artefatos reais: meses fora do alcance dão erro
claro; meses depois da janela de avaliação funcionam (decisão em tempo real)."""

from __future__ import annotations

import pytest

from adda import alocar, configuracao
from adda.configuracao import ErroConfiguracao

pytestmark = pytest.mark.reproducao  # usa painel e artefatos reais


@pytest.fixture(scope="module")
def cfg():
    return configuracao.carregar(configuracao.CONFIG_OFICIAL)


@pytest.mark.parametrize("mes, trecho", [
    ("2021-12", "anterior à janela"),
    ("2030-01", "depois do último mês do painel"),
    ("maio", "AAAA-MM"),
])
def test_mes_fora_do_alcance(cfg, mes, trecho):
    with pytest.raises(ErroConfiguracao, match=trecho):
        alocar.calcular(cfg, mes)


def test_mes_depois_da_avaliacao_funciona(cfg):
    a = alocar.calcular(cfg, "2026-06")
    assert a.atual.pesos.sum() == pytest.approx(1.0, abs=1e-6)
    assert any("depois da janela de avaliação" in aviso for aviso in a.avisos)
    assert a.anterior is not None and a.mudancas["giro"] is not None


def test_mes_sem_entradas_do_regime_pede_sem_regime(cfg):
    with pytest.raises(ErroConfiguracao, match="--sem-regime"):
        alocar.calcular(cfg, "2026-07")
    a = alocar.calcular(cfg, "2026-07", sem_regime=True)
    assert a.atual.regime is None and any("regime" in aviso for aviso in a.avisos)
    # o aviso serve à CLI e ao dashboard: não cita a flag da CLI
    assert any("pedido pelo usuário" in aviso for aviso in a.avisos) and not any("--sem-regime" in aviso for aviso in a.avisos)


def test_sensibilidade_reaproveita_os_artefatos_oficiais(cfg, tmp_path, capsys):
    """YAML do usuário com `artefatos: v6`: muda g sem retreinar, grava em outra pasta
    de saídas e não consegue regerar os artefatos oficiais."""
    import yaml

    from adda import __main__ as cli

    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    dados |= {"nome": "sens_g3", "artefatos": "v6"}
    dados["alocacao"]["g_regime"] = 3.0
    caminho = tmp_path / "sens.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    sens = configuracao.carregar(caminho)
    assert sens.pasta_artefatos == cfg.pasta_artefatos and sens.pasta_saidas.name == "sens_g3"

    mes = "2022-02"  # regime de estresse no JSON oficial: g muda a carteira
    assert alocar.calcular(sens, mes).atual.regime == 1
    assert not alocar.calcular(sens, mes).atual.pesos.round(8).equals(alocar.calcular(cfg, mes).atual.pesos.round(8))

    assert cli.main(["--config", str(caminho), "train", "--sobrescrever"]) == 2
    assert "só podem ser gerados com config/v6.yaml" in capsys.readouterr().err


def _yaml(tmp_path, mudar):
    import yaml

    dados = yaml.safe_load(configuracao.CONFIG_OFICIAL.read_text(encoding="utf-8"))
    mudar(dados)
    caminho = tmp_path / "meu.yaml"
    caminho.write_text(yaml.safe_dump(dados), encoding="utf-8")
    return caminho


def test_janela_alem_do_ultimo_retorno_e_recusada(tmp_path, capsys):
    from adda import __main__ as cli

    def mudar(d):
        d["nome"] = "janela_longa"
        d.pop("artefatos", None)  # modelos próprios: a oficial (v7) usa os da v6, que o train recusa refazer
        d["treino"]["janela_avaliacao"] = ["2022-01-01", "2026-07-31"]  # jul/2026 não tem retorno seguinte

    caminho = _yaml(tmp_path, mudar)
    for comando in (["train"], ["backtest"], ["allocate", "--mes", "2026-07"]):
        assert cli.main(["--config", str(caminho), *comando]) == 2
        assert "último mês com retorno do mês seguinte" in capsys.readouterr().err


def test_teto_inviavel_no_backtest_vira_mensagem(tmp_path, capsys):
    from adda import __main__ as cli

    def mudar(d):
        d |= {"nome": "teto_baixo", "artefatos": "v6"}
        d["alocacao"]["teto_por_ativo"] = 0.01

    assert cli.main(["--config", str(_yaml(tmp_path, mudar)), "backtest"]) == 2
    assert "não permite investir 100%" in capsys.readouterr().err


def test_estrutura_do_json(cfg, tmp_path):
    conteudo = alocar.para_json(alocar.calcular(cfg, "2024-03", configuracao="structured"))
    assert conteudo["mes_decisao"] == "2024-03" and conteudo["carteira_para"] == "2024-04"
    assert conteudo["views"] == {}  # structured tem IC de validação <= 0: sem views
    assert any("sem views" in aviso for aviso in conteudo["avisos"])
    assert abs(sum(conteudo["pesos"].values()) - 1) < 1e-4
