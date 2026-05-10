"""
unsupervised.py
===============
Unsupervised analyses on FD004:

  A. Recover the SIX operating regimes by clustering the three op-setting
     columns (KMeans, k=6).
  B. Discover latent ENGINE HEALTH STAGES — PCA on the regime-normalized
     sensor matrix, then KMeans on the principal components. Validate
     against the known RUL by computing the average RUL per cluster.

This module is independent of the supervised models — it consumes the
output of `FD004Preprocessor.transform(...)` and returns labels + scores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import davies_bouldin_score, silhouette_score


@dataclass
class UnsupervisedResults:
    regime_labels: np.ndarray
    regime_silhouette: float
    regime_db: float

    pca: PCA
    pca_explained_variance_ratio: np.ndarray
    health_labels: np.ndarray
    health_silhouette: float
    health_db: float
    health_avg_rul: pd.DataFrame  # cluster -> avg RUL


def fit_regime_clusters(op_settings: np.ndarray, k: int = 6, random_state: int = 0
                        ) -> Tuple[np.ndarray, float, float, KMeans]:
    """KMeans on the three op-setting columns to recover the 6 regimes."""
    km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
    labels = km.fit_predict(op_settings)
    sil = silhouette_score(op_settings, labels) if len(np.unique(labels)) > 1 else float("nan")
    db = davies_bouldin_score(op_settings, labels) if len(np.unique(labels)) > 1 else float("nan")
    return labels, sil, db, km


def fit_health_stages(sensor_matrix: np.ndarray,
                       n_components: int = 5,
                       n_stages: int = 4,
                       random_state: int = 0
                       ) -> Tuple[PCA, np.ndarray, np.ndarray, float, float]:
    """PCA → KMeans on PCs to recover latent engine health stages."""
    pca = PCA(n_components=n_components, random_state=random_state)
    pcs = pca.fit_transform(sensor_matrix)
    km = KMeans(n_clusters=n_stages, n_init=10, random_state=random_state)
    labels = km.fit_predict(pcs)
    sil = silhouette_score(pcs, labels) if len(np.unique(labels)) > 1 else float("nan")
    db = davies_bouldin_score(pcs, labels) if len(np.unique(labels)) > 1 else float("nan")
    return pca, pcs, labels, sil, db


def run_unsupervised_pipeline(train_df_norm: pd.DataFrame,
                                informative_sensors: List[str],
                                n_regimes: int = 6,
                                n_health_stages: int = 4,
                                pca_components: int = 5,
                                random_state: int = 0
                                ) -> UnsupervisedResults:
    """Run both unsupervised analyses on the regime-normalized training frame."""
    # A. Regime clustering on the raw op-setting columns. We refit here for the
    # purpose of producing scoreboard metrics; the preprocessor already uses
    # the same KMeans for normalization.
    op_cols = [c for c in train_df_norm.columns if c.startswith("op_setting_")]
    regime_labels, reg_sil, reg_db, _ = fit_regime_clusters(
        train_df_norm[op_cols].values, k=n_regimes, random_state=random_state
    )

    # B. Health-stage clustering on PCA of the regime-normalized sensors.
    sensor_mat = train_df_norm[informative_sensors].values
    pca, pcs, health_labels, hs_sil, hs_db = fit_health_stages(
        sensor_mat, n_components=pca_components, n_stages=n_health_stages, random_state=random_state
    )

    # Validate health stages against true RUL — meaningful clusters should
    # show monotonically decreasing avg RUL as the cluster moves "deeper"
    # into degradation.
    avg_rul = (
        pd.DataFrame({"cluster": health_labels, "RUL": train_df_norm["RUL"].values})
        .groupby("cluster")["RUL"].agg(["mean", "median", "std", "count"])
        .sort_values("mean", ascending=False)
        .reset_index()
    )

    return UnsupervisedResults(
        regime_labels=regime_labels,
        regime_silhouette=float(reg_sil),
        regime_db=float(reg_db),
        pca=pca,
        pca_explained_variance_ratio=pca.explained_variance_ratio_,
        health_labels=health_labels,
        health_silhouette=float(hs_sil),
        health_db=float(hs_db),
        health_avg_rul=avg_rul,
    )
