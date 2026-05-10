"""
xgb_model.py
============
XGBoost RUL regressor on rolling-window tabular features.
Strong, interpretable classical baseline — see Babu et al. (2016) and
Zheng et al. (2017) for the same feature design used in the literature.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from xgboost import XGBRegressor


@dataclass
class XGBConfig:
    n_estimators: int = 500
    max_depth: int = 6
    learning_rate: float = 0.05
    subsample: float = 0.85
    colsample_bytree: float = 0.85
    reg_lambda: float = 1.0
    early_stopping_rounds: int = 30
    random_state: int = 0


def train_xgb(X_train: pd.DataFrame, y_train: np.ndarray,
              X_val: pd.DataFrame | None = None, y_val: np.ndarray | None = None,
              config: XGBConfig | None = None) -> XGBRegressor:
    cfg = config or XGBConfig()
    model = XGBRegressor(
        n_estimators=cfg.n_estimators,
        max_depth=cfg.max_depth,
        learning_rate=cfg.learning_rate,
        subsample=cfg.subsample,
        colsample_bytree=cfg.colsample_bytree,
        reg_lambda=cfg.reg_lambda,
        random_state=cfg.random_state,
        objective="reg:squarederror",
        tree_method="hist",
        early_stopping_rounds=cfg.early_stopping_rounds if X_val is not None else None,
        verbosity=0,
    )
    fit_kwargs = {}
    if X_val is not None and y_val is not None:
        fit_kwargs["eval_set"] = [(X_val, y_val)]
        fit_kwargs["verbose"] = False
    model.fit(X_train, y_train, **fit_kwargs)
    return model


def predict_xgb(model: XGBRegressor, X: pd.DataFrame) -> np.ndarray:
    return model.predict(X)


def feature_importance(model: XGBRegressor, top_k: int = 20) -> pd.DataFrame:
    fi = pd.Series(model.feature_importances_, index=model.feature_names_in_)
    return fi.sort_values(ascending=False).head(top_k).reset_index().rename(
        columns={"index": "feature", 0: "importance"}
    )
