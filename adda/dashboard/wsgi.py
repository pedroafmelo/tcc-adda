"""Entrada para servidores WSGI (ex.: Railway):
`gunicorn adda.dashboard.wsgi:server --bind 0.0.0.0:$PORT --workers 1 --timeout 180`.
YAML em `ADDA_CONFIG` (padrão: o oficial). Cada processo carrega o painel uma vez (20 s a ~1 min);
o `--timeout` evita que o gunicorn mate o processo durante a carga (padrão: 30 s).
Senha obrigatória em `ADDA_SENHA` (usuário `adda`): sem ela o processo nem sobe."""

import os
from pathlib import Path

import adda  # noqa: F401 -- fixa as threads antes de torch/xgboost
from adda import configuracao
from adda.dashboard import app
from relatorio import tempos

senha = os.environ.get("ADDA_SENHA")
if not senha:
    raise RuntimeError("Defina ADDA_SENHA (usuário: adda) antes de publicar o dashboard -- "
                       "as carteiras derivam de dados licenciados da Economatica.")
tempos.ARQUIVO = Path(os.devnull)  # o dashboard não grava nada (nem o cronômetro)
cfg = configuracao.carregar(os.environ.get("ADDA_CONFIG", configuracao.CONFIG_OFICIAL))
server = app.criar_app(cfg).server
app.proteger(server, senha)
