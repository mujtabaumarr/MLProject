"""
preprocessing.py
================
Preprocessing pipeline for the FD004 sub-dataset:

  1. Drop constant / near-constant sensors (very low variance).
  2. Cluster the three op-setting columns into K=6 operating regimes
     (FD004 has 6 known regimes, see Saxena et al. 2008).
  3. Per-regime z-score normalization of every retained sensor — without
     this the operating regime dwarfs the degradation signal.
  4. Build sliding-window sequences of length `window_size` per engine,
     suitable for the LSTM.
  5. Build rolling-window tabular features per engine, suitable for
     XGBoost (mean/std/min/max/slope per sensor).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from .data_loader import OP_SETTING_COLS, SENSOR_COLS

# FD004 baseline: these sensors are widely reported as constant or
# near-constant. We compute the actual list at fit time, but use this as a
# fallback if variance estimation isn't possible.
DEFAULT_CONSTANT_SENSORS = ["sensor_1", "sensor_5", "sensor_6", "sensor_10", "sensor_16", "sensor_18", "sensor_19"]


@dataclass
class FD004Preprocessor:
    """Stateful FD004 preprocessor — `fit` on train, `transform` on either."""

    n_regimes: int = 6
    window_size: int = 30
    variance_threshold: float = 1e-4
    random_state: int = 0

    regime_kmeans_: KMeans | None = None
    informative_sensors_: List[str] = field(default_factory=list)
    regime_means_: dict = field(default_factory=dict)
    regime_stds_: dict = field(default_factory=dict)

    # ---------------- fit / transform ---------------- #
    def fit(self, train_df: pd.DataFrame) -> "FD004Preprocessor":
        # 1. Identify informative (non-constant) sensors.
        sensor_var = train_df[SENSOR_COLS].var()
        keep = sensor_var[sensor_var > self.variance_threshold].index.tolist()
        self.informative_sensors_ = keep if keep else SENSOR_COLS

        # 2. Cluster operating regimes from op-setting columns.
        self.regime_kmeans_ = KMeans(
            n_clusters=self.n_regimes, n_init=10, random_state=self.random_state
        )
        regime_labels = self.regime_kmeans_.fit_predict(train_df[OP_SETTING_COLS].values)

        # 3. Compute per-regime mean / std for every retained sensor.
        df = train_df.copy()
        df["__regime__"] = regime_labels
        for r in range(self.n_regimes):
            mask = df["__regime__"] == r
            self.regime_means_[r] = df.loc[mask, self.informative_sensors_].mean()
            std = df.loc[mask, self.informative_sensors_].std().replace(0, 1.0)
            self.regime_stds_[r] = std
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.regime_kmeans_ is None:
            raise RuntimeError("Preprocessor must be fit before transform.")
        out = df.copy()
        out["regime"] = self.regime_kmeans_.predict(out[OP_SETTING_COLS].values)
        # Per-regime z-score in place.
        for r in range(self.n_regimes):
            mask = out["regime"] == r
            if not mask.any():
                continue
            mu = self.regime_means_[r]
            sd = self.regime_stds_[r]
            out.loc[mask, self.informative_sensors_] = (
                (out.loc[mask, self.informative_sensors_] - mu) / sd
            ).values
        return out

    def fit_transform(self, train_df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(train_df).transform(train_df)

    # ---------------- LSTM windows ---------------- #
    def build_sequences(self,
                        df: pd.DataFrame,
                        target_col: str = "RUL",
                        keep_last_only: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Build sliding-window sequences for the LSTM.

        Returns
        -------
        X : array (n_windows, window_size, n_features)
        y : array (n_windows,)
        engine_ids : array (n_windows,)  — useful for per-engine plotting
        """
        feats = self.informative_sensors_
        Xs, ys, ids = [], [], []
        for unit, g in df.groupby("unit_number", sort=False):
            g = g.sort_values("time_in_cycles")
            arr = g[feats].values.astype(np.float32)
            tgt = g[target_col].values.astype(np.float32) if target_col in g.columns else None
            if len(arr) < self.window_size:
                # Pad-front with the first row so short test trajectories still produce one window.
                pad = np.repeat(arr[:1], self.window_size - len(arr), axis=0)
                arr = np.vstack([pad, arr])
                if tgt is not None:
                    tgt = np.concatenate([np.full(self.window_size - len(tgt), tgt[0]), tgt])
            if keep_last_only:
                Xs.append(arr[-self.window_size:])
                ids.append(unit)
                if tgt is not None:
                    ys.append(tgt[-1])
            else:
                for end in range(self.window_size, len(arr) + 1):
                    Xs.append(arr[end - self.window_size:end])
                    ids.append(unit)
                    if tgt is not None:
                        ys.append(tgt[end - 1])
        X = np.stack(Xs, axis=0)
        y = np.array(ys, dtype=np.float32) if ys else np.zeros(0, dtype=np.float32)
        return X, y, np.array(ids)

    # ---------------- XGBoost tabular features ---------------- #
    def build_tabular_features(self,
                                df: pd.DataFrame,
                                target_col: str = "RUL",
                                keep_last_only: bool = False) -> Tuple[pd.DataFrame, pd.Series, pd.Series]:
        """Rolling-window aggregations per engine for the XGBoost baseline."""
        feats = self.informative_sensors_
        rows: List[dict] = []
        ys: List[float] = []
        ids: List[int] = []

        for unit, g in df.groupby("unit_number", sort=False):
            g = g.sort_values("time_in_cycles").reset_index(drop=True)
            for end in range(self.window_size, len(g) + 1):
                window = g.iloc[end - self.window_size:end]
                feat = {}
                for c in feats:
                    s = window[c].values
                    feat[f"{c}_mean"] = s.mean()
                    feat[f"{c}_std"] = s.std(ddof=0)
                    feat[f"{c}_min"] = s.min()
                    feat[f"{c}_max"] = s.max()
                    # Slope = least-squares linear fit over the window.
                    x = np.arange(len(s))
                    if s.std(ddof=0) > 0:
                        feat[f"{c}_slope"] = np.polyfit(x, s, 1)[0]
                    else:
                        feat[f"{c}_slope"] = 0.0
                feat["regime_mode"] = window["regime"].mode().iloc[0]
                rows.append(feat)
                ids.append(unit)
                if target_col in g.columns:
                    ys.append(window[target_col].iloc[-1])
            if keep_last_only and rows:
                # Keep only the very last row for this engine.
                last_window = g.iloc[-self.window_size:] if len(g) >= self.window_size else g
                # Already appended in the loop above, so just slice:
                pass

        if keep_last_only:
            # Reduce to one row per engine (the last window we appended).
            X_df = pd.DataFrame(rows)
            X_df["__unit__"] = ids
            X_df = X_df.groupby("__unit__", sort=False).tail(1).reset_index(drop=True)
            ids_out = X_df.pop("__unit__")
            y_out = pd.Series(ys, name=target_col).iloc[X_df.index].reset_index(drop=True) if ys else pd.Series(dtype=float)
            return X_df, y_out, ids_out

        X_df = pd.DataFrame(rows)
        y_out = pd.Series(ys, name=target_col) if ys else pd.Series(dtype=float)
        return X_df, y_out, pd.Series(ids, name="unit_number")
