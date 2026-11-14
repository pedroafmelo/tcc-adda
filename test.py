import pandas as pd

from mega_brain import consolidacao, painel, runner
from modelagem import dados, orquestracao, particao, recorrentes
from alocacao import covariancia, views, black_litterman, backtest

panel_df = painel.construir_painel()
retorno_futuro = runner.calcular_retorno_futuro(panel_df)
configs = consolidacao.montar_configuracoes()
X = dados.montar_matriz_features(configs["dspy"], panel_df)

datas = panel_df.index.get_level_values("data")
janelas = particao.gerar_janelas_walk_forward(datas, *painel.JANELA_AVALIACAO)
previsoes = orquestracao.rodar_walk_forward_sequencial(
    recorrentes.prever_lstm, X, retorno_futuro, janelas, lookback=12
)

retorno = covariancia.retorno_realizado(panel_df)
ibov_futuro = painel.carregar_ibovespa()
data_corte = pd.Timestamp("2023-06-01")

# membros = covariancia.membros_investiveis(panel_df, retorno, data_corte)
# sigma = covariancia.matriz_covariancia(retorno, panel_df, data_corte)
# pesos_mkt = covariancia.pesos_mercado(panel_df, data_corte, retorno)
# delta = covariancia.delta_mercado(ibov_futuro, panel_df, data_corte)
# pi = covariancia.prior_equilibrio(sigma, pesos_mkt, delta)

# q = views.views_do_mes(previsoes, data_corte, membros)
# omega = views.omega_das_views(sigma, q)

# posterior, m = black_litterman.posterior_black_litterman(sigma, pi, q, omega, tau=views.TAU)

pesos_mes = backtest.run_backtest(previsoes, panel_df, retorno, ibov_futuro, data_corte,
                                  com_regime=True, peso_maximo=0.1)

breakpoint()

# print("ativos com view (Q):", len(q))
# print("ativos investiveis (Pi):", len(pi))
# print()

# sem_view = pi.index.difference(q.index)
# print("um ativo SEM view, comparando Pi (prior) vs posterior:")
# exemplo = sem_view[0]
# print(f"  {exemplo}: Pi={pi[exemplo]:.5f}  posterior={posterior[exemplo]:.5f}  mudou? {pi[exemplo] != posterior[exemplo]}")

# print()
# print("um ativo COM view, comparando Pi vs Q vs posterior:")
# exemplo2 = q.index[0]
# print(f"  {exemplo2}: Pi={pi[exemplo2]:.5f}  Q={q[exemplo2]:.5f}  posterior={posterior[exemplo2]:.5f}")
