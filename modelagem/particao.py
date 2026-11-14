"""Passo 3 da Etapa 3: split walk-forward reutilizável pelos 4 modelos --
expanding window (treino sempre do início disponível até o mês anterior ao
teste), blocos de teste anuais dentro da janela de avaliação. Janela de
treino mínima configurável (etapa_3.md seção 6: "sem look-ahead ... pra
tuning de hiperparâmetros e construção de sequência das RNNs") -- o treino
de cada bloco nunca inclui um mês igual ou posterior ao início do teste."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class JanelaWalkForward:
    ano: int
    teste_inicio: pd.Timestamp
    teste_fim: pd.Timestamp


def gerar_janelas_walk_forward(
    datas: pd.DatetimeIndex,
    inicio_avaliacao: str,
    fim_avaliacao: str,
    treino_minimo_anos: int = 2,
) -> list[JanelaWalkForward]:
    """Um bloco de teste por ano dentro de [inicio_avaliacao, fim_avaliacao].
    Levanta erro se o histórico disponível antes do primeiro bloco for menor
    que `treino_minimo_anos` -- proteção contra treinar com pouquíssimo
    histórico sem perceber."""
    datas = pd.DatetimeIndex(datas).unique().sort_values()
    inicio_avaliacao = pd.Timestamp(inicio_avaliacao)
    fim_avaliacao = pd.Timestamp(fim_avaliacao)

    janelas = []
    for ano in range(inicio_avaliacao.year, fim_avaliacao.year + 1):
        teste_inicio = max(pd.Timestamp(f"{ano}-01-01"), inicio_avaliacao)
        teste_fim = min(pd.Timestamp(f"{ano}-12-31"), fim_avaliacao)

        meses_treino = (datas < teste_inicio).sum()
        if meses_treino < treino_minimo_anos * 12:
            raise ValueError(
                f"treino disponível pro ano {ano} tem só {meses_treino} meses, "
                f"menor que o mínimo de {treino_minimo_anos * 12} ({treino_minimo_anos} anos)"
            )

        janelas.append(JanelaWalkForward(ano=ano, teste_inicio=teste_inicio, teste_fim=teste_fim))

    return janelas


def mascaras_treino_teste(datas: pd.Index, janela: JanelaWalkForward) -> tuple[pd.Series, pd.Series]:
    """Máscaras booleanas (treino = tudo antes do teste, teste = o ano da
    janela) a partir de qualquer índice de datas -- reaproveitada tanto pros
    modelos tabulares (índice do DataFrame) quanto pras sequências das RNNs
    (índice dos rótulos em modelagem/sequencias.py)."""
    treino_mask = datas < janela.teste_inicio
    teste_mask = (datas >= janela.teste_inicio) & (datas <= janela.teste_fim)
    return treino_mask, teste_mask


def dividir_treino_teste(
    X: pd.DataFrame, y: pd.Series, janela: JanelaWalkForward
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    """Recorta X/y em treino (tudo antes do teste) e teste (o ano da janela).
    Assume índice (ativo, data)."""
    datas = X.index.get_level_values("data")
    treino_mask, teste_mask = mascaras_treino_teste(datas, janela)

    return X[treino_mask], y[treino_mask], X[teste_mask], y[teste_mask]
