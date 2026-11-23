"""ADDA -- alocação dinâmica com Black-Litterman, views de ML e regime (CLI: `python -m adda`)."""

# `modelagem` fixa OMP_NUM_THREADS=1 e as threads do torch ANTES de torch/xgboost
# serem importados (evita travamento no macOS e mantém o treino igual ao oficial).
import modelagem  # noqa: F401
