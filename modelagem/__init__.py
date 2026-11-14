"""Etapa 3 (ADFS): modelagem preditiva -- RF, XGBoost, LSTM, GRU sobre as 4
configurações de features (Baseline/Structured/DSPy/Combined) montadas na
Etapa 2. Ver .claude/etapa_3.md pro contexto e .claude/etapa_3_status.md pro
checkpoint de progresso."""

import os

# XGBoost e PyTorch linkam runtimes OpenMP diferentes -- treinar um XGBoost e,
# no MESMO processo, rodar um .backward() do PyTorch trava silenciosamente
# (sem erro, sem uso de CPU, sem nunca sair) no macOS. Precisa ser setado
# antes de qualquer submódulo importar xgboost/torch -- por isso mora aqui no
# __init__, não em arvores.py/recorrentes.py isoladamente. Reproduzido
# isoladamente (RF/XGBoost seguido de backward() do LSTM) e confirmado que
# resolve.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import torch as _torch  # noqa: E402 -- import tardio de propósito, ver acima

_torch.set_num_threads(1)
