"""CLI do ADDA: `uv run python -m adda <comando> [--config config/v7.yaml]`.

Ciclo de decisão (mensal):  update-data -> train (ano novo) -> allocate --mes AAAA-MM
Reprodução do artigo:       backtest
Ciclo de pesquisa (offline): features -> select -> train -> regime -> backtest -> ablate"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import adda  # noqa: F401 -- fixa as threads antes de torch/xgboost
from adda import configuracao
from adda.configuracao import CONFIG_OFICIAL, ErroConfiguracao


def _painel(cfg):
    from mega_brain import painel

    configuracao.aplicar(cfg)
    return painel.construir_painel()


def cmd_train(cfg, args):
    from adda import artefatos

    pasta = artefatos.gerar_modelos(cfg, _painel(cfg), sobrescrever=args.sobrescrever, ate=args.ate)
    print(f"modelos salvos em {pasta}/modelos")


def cmd_regime(cfg, args):
    from adda import artefatos

    print(f"SJM salvo em {artefatos.gerar_regime(cfg, _painel(cfg), sobrescrever=args.sobrescrever)}")


def cmd_backtest(cfg, args):
    from adda import backtest

    ctx = backtest.preparar(cfg)
    resultado = backtest.rodar(cfg, ctx)
    destino = backtest.escrever(cfg, resultado, ctx, Path(args.saida) if args.saida else None)
    print(f"\nresultados em {destino}")


def cmd_allocate(cfg, args):
    from adda import alocar

    saida = alocar.alocar(cfg, args.mes, configuracao=args.configuracao, sem_regime=args.sem_regime)
    print(f"\ncarteira e relatório em {saida['pasta']}")


def cmd_select(cfg, args):
    from adda import fases

    fases.selecionar(cfg, _painel(cfg))


def cmd_features(cfg, args):
    from adda import fases

    fases.gerar_features(cfg, _painel(cfg), rodadas=args.rodadas, confirmar=args.confirmar)


def cmd_ablate(cfg, args):
    from adda import fases

    fases.ablar(cfg, args.tipo, args.sementes)


def cmd_update_data(cfg, args):
    from adda import dados

    dados.atualizar(args.fontes, economatica_csv=args.economatica_csv, cfg=cfg,
                    aceitar_divergencias=args.aceitar_divergencias)


def cmd_dashboard(cfg, args):
    from adda.dashboard.app import criar_app
    from relatorio import tempos

    tempos.ARQUIVO = Path(os.devnull)  # o dashboard não grava nada (nem o cronômetro em saidas/)
    print("carregando painel, modelos e previsões (~20 s)...")
    app = criar_app(cfg)
    print(f"dashboard em http://{args.host}:{args.port}  (Ctrl+C para sair)")
    app.run(host=args.host, port=args.port, debug=False)


def montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="adda", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(CONFIG_OFICIAL), help="YAML de configuração (padrão: config/v7.yaml, o oficial)")
    sub = parser.add_subparsers(dest="comando", required=True, metavar="comando")

    p = sub.add_parser("train", help="treina e salva os modelos por bloco anual")
    p.add_argument("--ate", type=int, help="último ano a treinar (padrão: o ano do último mês do painel)")
    p.add_argument("--sobrescrever", action="store_true", help="substitui modelos já salvos nessa pasta")
    p.set_defaults(fn=cmd_train)

    p = sub.add_parser("regime", help="ajusta e salva o modelo de regime (SJM)")
    p.add_argument("--sobrescrever", action="store_true")
    p.set_defaults(fn=cmd_regime)

    p = sub.add_parser("backtest", help="reproduz tabelas e figuras na janela de avaliação, a partir dos artefatos")
    p.add_argument("--saida", help="pasta de saída (padrão: saidas/<nome>/backtest)")
    p.set_defaults(fn=cmd_backtest)

    p = sub.add_parser("allocate", help="carteira de um mês + relatório PDF")
    p.add_argument("--mes", required=True, help="mês de decisão AAAA-MM (dados até o fim do mês; carteira para o mês seguinte)")
    p.add_argument("--configuracao", choices=configuracao.CONFIGURACOES, help="sobrepõe alocacao.configuracao do YAML")
    p.add_argument("--sem-regime", action="store_true", help="ignora o regime (fator 1); use quando faltar entrada do SJM no mês")
    p.set_defaults(fn=cmd_allocate)

    p = sub.add_parser("select", help="seleção de modelo e hiperparâmetros na janela de seleção (~25 min)")
    p.set_defaults(fn=cmd_select)

    p = sub.add_parser("features", help="ciclo de pesquisa: gera features com LLM e refaz o Top-10 (pago)")
    p.add_argument("--rodadas", type=int, default=2)
    p.add_argument("--confirmar", action="store_true", help="confirma o custo (~US$ 6 por rodada completa)")
    p.set_defaults(fn=cmd_features)

    p = sub.add_parser("ablate", help="ablações da configuração oficial (pesado)")
    p.add_argument("tipo", choices=["trends_por_ativo", "trends_macro", "regime", "resumo"])
    p.add_argument("--sementes", type=int, default=100)
    p.set_defaults(fn=cmd_ablate)

    p = sub.add_parser("update-data", help="baixa dados novos (gravados como snapshots novos; o YAML oficial não muda)")
    p.add_argument("--fontes", nargs="+", default=["macro", "vix", "trends", "fatores"],
                   choices=["macro", "vix", "trends", "fatores", "economatica"])
    p.add_argument("--economatica-csv", help="pasta com os CSVs exportados da Economatica (para --fontes economatica)")
    p.add_argument("--aceitar-divergencias", action="store_true",
                   help="importa o export da Economatica mesmo que não bata com o snapshot em uso (registra em conferencia.md)")
    p.set_defaults(fn=cmd_update_data)

    p = sub.add_parser("dashboard", help="resultados, carteira do mês e simulação de g, teto e custo no navegador")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 para aceitar conexões de fora (servidor)")
    # default em texto: o argparse só converte (e reclama de PORT inválido) quando o comando é o dashboard
    p.add_argument("--port", type=int, default=os.environ.get("PORT", "8050"), help="padrão: $PORT ou 8050")
    p.set_defaults(fn=cmd_dashboard)
    for p in sub.choices.values():  # aceita `adda <comando> --config x.yaml`; SUPPRESS preserva o --config dado antes do comando
        p.add_argument("--config", default=argparse.SUPPRESS, help="o mesmo --config, depois do comando")
    return parser


def _silenciar_ruido() -> None:
    """Avisos de bibliotecas que não dizem nada ao usuário da CLI."""
    import logging
    import warnings

    warnings.filterwarnings("ignore", message=r"This use of ``\*`` has resulted in matrix multiplication")  # riskfolio/cvxpy
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    for nome in ("matplotlib.font_manager", "fontTools", "fontTools.subset"):
        logging.getLogger(nome).setLevel(logging.ERROR)


def main(argv: list[str] | None = None) -> int:
    _silenciar_ruido()
    args = montar_parser().parse_args(argv)
    try:
        cfg = configuracao.carregar(args.config)
        _redirecionar_tempos(cfg)
        args.fn(cfg, args)
    except (ErroConfiguracao, ValueError, FileNotFoundError) as erro:  # mensagem, não traceback
        print(f"erro: {erro}", file=sys.stderr)
        return 2
    return 0


def _redirecionar_tempos(cfg) -> None:
    """Cronômetro das etapas vai para as saídas da versão, não para o registro da pesquisa."""
    from relatorio import tempos

    tempos.ARQUIVO = cfg.pasta_saidas / "tempos_execucao.jsonl"


if __name__ == "__main__":
    sys.exit(main())
