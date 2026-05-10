"""
evaluation.py
=============
Metrics for the FD004 RUL prediction project.

Supervised:
  - RMSE
  - MAE
  - NASA CMAPSS score (Saxena 2008): asymmetric, penalises late predictions

Unsupervised:
  - silhouette_score
  - davies_bouldin_score
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def cmapss_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """NASA C-MAPSS asymmetric scoring function (Saxena et al., 2008).

        d  = y_pred - y_true
        s  = sum( exp(-d/13) - 1 )  if d <  0   (early prediction)
        s += sum( exp( d/10) - 1 )  if d >= 0   (late  prediction)
    """
    d = y_pred.astype(np.float64) - y_true.astype(np.float64)
    early = d < 0
    late = ~early
    score = 0.0
    if early.any():
        score += float(np.sum(np.exp(-d[early] / 13.0) - 1.0))
    if late.any():
        score += float(np.sum(np.exp(d[late] / 10.0) - 1.0))
    return score


@dataclass
class SupervisedMetrics:
    rmse: float
    mae: float
    cmapss_score: float

    def as_dict(self) -> dict:
        return {"RMSE": self.rmse, "MAE": self.mae, "NASA_score": self.cmapss_score}


def evaluate_supervised(y_true: np.ndarray, y_pred: np.ndarray) -> SupervisedMetrics:
    return SupervisedMetrics(
        rmse=rmse(y_true, y_pred),
        mae=mae(y_true, y_pred),
        cmapss_score=cmapss_score(y_true, y_pred),
    )
