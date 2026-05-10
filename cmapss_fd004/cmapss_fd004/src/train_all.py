"""
train_all.py
============
End-to-end pipeline: load FD004 -> preprocess -> run unsupervised
clustering -> train XGBoost + LSTM -> evaluate -> save scoreboard
and per-engine prediction trajectories.

Run:
    python -m src.train_all
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .data_loader import (
    OP_SETTING_COLS,
    SENSOR_COLS,
    add_rul_test,
    add_rul_train,
    load_raw,
    make_synthetic_fd004,
)
from .evaluation import evaluate_supervised
from .lstm_model import LSTMConfig, predict_lstm, train_lstm
from .preprocessing import FD004Preprocessor
from .unsupervised import run_unsupervised_pipeline
from .xgb_model import XGBConfig, predict_xgb, train_xgb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"


def main(rul_cap: int = 125,
         window_size: int = 30,
         lstm_epochs: int = 12,
         use_synthetic_if_missing: bool = True,
         random_state: int = 0) -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)

    # ----------- 1. Load raw data ----------- #
    real_files = ["train_FD004.txt", "test_FD004.txt", "RUL_FD004.txt"]
    have_real = all((DATA / f).exists() for f in real_files)

    if not have_real:
        if use_synthetic_if_missing:
            print(f"[train_all] No real FD004 files in {DATA} — generating synthetic surrogate.")
            make_synthetic_fd004(DATA, n_train_engines=30, n_test_engines=30, rng_seed=random_state)
            data_source = "synthetic"
        else:
            raise FileNotFoundError(f"FD004 files not found in {DATA}")
    else:
        data_source = "real"

    train_df_raw, test_df_raw, rul_test = load_raw(DATA, subset="FD004")
    print(f"[train_all] data_source={data_source} | train rows={len(train_df_raw):,} | test rows={len(test_df_raw):,}")

    # ----------- 2. Add RUL targets ----------- #
    train_df = add_rul_train(train_df_raw, cap=rul_cap)
    test_df = add_rul_test(test_df_raw, rul_test, cap=rul_cap)

    # ----------- 3. Preprocess (regime detection, normalization) ----------- #
    pre = FD004Preprocessor(n_regimes=6, window_size=window_size, random_state=random_state)
    train_norm = pre.fit_transform(train_df)
    test_norm = pre.transform(test_df)
    print(f"[train_all] informative sensors kept: {len(pre.informative_sensors_)} / 21")
    joblib.dump(pre, RESULTS / "preprocessor.joblib")

    # ----------- 4. Unsupervised analysis ----------- #
    unsup = run_unsupervised_pipeline(
        train_norm,
        informative_sensors=pre.informative_sensors_,
        n_regimes=6,
        n_health_stages=4,
        pca_components=5,
        random_state=random_state,
    )
    print(f"[train_all] regime  silhouette={unsup.regime_silhouette:.3f} | DB={unsup.regime_db:.3f}")
    print(f"[train_all] health  silhouette={unsup.health_silhouette:.3f} | DB={unsup.health_db:.3f}")
    unsup.health_avg_rul.to_csv(RESULTS / "health_stage_avg_rul.csv", index=False)

    # PCA explained variance plot
    plt.figure(figsize=(6, 3.5))
    cum = np.cumsum(unsup.pca_explained_variance_ratio)
    plt.bar(range(1, len(cum) + 1), unsup.pca_explained_variance_ratio, alpha=0.7, label="per-PC")
    plt.plot(range(1, len(cum) + 1), cum, "o-", color="darkred", label="cumulative")
    plt.xlabel("Principal component"); plt.ylabel("Explained variance ratio")
    plt.title("PCA on regime-normalized sensors")
    plt.legend(); plt.tight_layout()
    plt.savefig(RESULTS / "pca_variance.png", dpi=140); plt.close()

    # ----------- 5. XGBoost: tabular features ----------- #
    print("[train_all] building XGBoost tabular features ...")
    Xtr_xgb, ytr_xgb, _ = pre.build_tabular_features(train_norm, target_col="RUL", keep_last_only=False)
    Xte_xgb, yte_xgb, te_units_xgb = pre.build_tabular_features(test_norm, target_col="RUL", keep_last_only=True)
    print(f"[train_all] XGB train shape={Xtr_xgb.shape}, test shape={Xte_xgb.shape}")

    # 80/20 random split for early stopping.
    rng = np.random.default_rng(random_state)
    idx = rng.permutation(len(Xtr_xgb))
    cut = int(0.85 * len(idx))
    tr_idx, va_idx = idx[:cut], idx[cut:]
    xgb = train_xgb(
        Xtr_xgb.iloc[tr_idx], ytr_xgb.iloc[tr_idx].values,
        Xtr_xgb.iloc[va_idx], ytr_xgb.iloc[va_idx].values,
        config=XGBConfig(random_state=random_state),
    )
    joblib.dump(xgb, RESULTS / "xgb_model.joblib")
    yhat_xgb = predict_xgb(xgb, Xte_xgb)
    xgb_metrics = evaluate_supervised(yte_xgb.values, yhat_xgb)

    # ----------- 6. LSTM: sequences ----------- #
    print("[train_all] building LSTM windows ...")
    Xtr_seq, ytr_seq, _ = pre.build_sequences(train_norm, target_col="RUL", keep_last_only=False)
    Xte_seq, yte_seq, te_units_seq = pre.build_sequences(test_norm, target_col="RUL", keep_last_only=True)
    print(f"[train_all] LSTM train shape={Xtr_seq.shape}, test shape={Xte_seq.shape}")

    # Random val split for monitoring.
    idx2 = rng.permutation(len(Xtr_seq))
    cut2 = int(0.9 * len(idx2))
    tr2, va2 = idx2[:cut2], idx2[cut2:]
    cfg = LSTMConfig(epochs=lstm_epochs)
    model_lstm, hist = train_lstm(
        Xtr_seq[tr2], ytr_seq[tr2],
        Xtr_seq[va2], ytr_seq[va2],
        cfg=cfg, verbose=True,
    )
    yhat_lstm = predict_lstm(model_lstm, Xte_seq, batch_size=cfg.batch_size, device=cfg.device)
    lstm_metrics = evaluate_supervised(yte_seq, yhat_lstm)

    # Persist torch state dict.
    import torch
    torch.save({"state_dict": model_lstm.state_dict(),
                "n_features": Xtr_seq.shape[-1],
                "window_size": window_size,
                "informative_sensors": pre.informative_sensors_},
               RESULTS / "lstm_model.pt")

    # Loss curve plot
    plt.figure(figsize=(6, 3.5))
    plt.plot(hist["train_loss"], label="train")
    if hist["val_loss"]:
        plt.plot(hist["val_loss"], label="val")
    plt.xlabel("Epoch"); plt.ylabel("MSE loss"); plt.title("LSTM training")
    plt.legend(); plt.tight_layout()
    plt.savefig(RESULTS / "lstm_loss.png", dpi=140); plt.close()

    # ----------- 7. Scoreboard ----------- #
    rows = [
        {"Model": "XGBoost",  **xgb_metrics.as_dict()},
        {"Model": "LSTM",     **lstm_metrics.as_dict()},
    ]
    scoreboard = pd.DataFrame(rows)
    scoreboard.to_csv(RESULTS / "scoreboard.csv", index=False)

    unsup_score = pd.DataFrame([
        {"Method": "KMeans (regimes)", "k": 6, "silhouette": unsup.regime_silhouette, "davies_bouldin": unsup.regime_db},
        {"Method": "PCA + KMeans (health)", "k": 4, "silhouette": unsup.health_silhouette, "davies_bouldin": unsup.health_db},
    ])
    unsup_score.to_csv(RESULTS / "unsupervised_scoreboard.csv", index=False)

    # Per-engine pred-vs-actual plot (test)
    plt.figure(figsize=(7, 4))
    order = np.argsort(yte_xgb.values)
    plt.plot(yte_xgb.values[order], label="True RUL", linewidth=2)
    plt.plot(yhat_xgb[order], label="XGBoost",  alpha=0.85)
    plt.plot(yhat_lstm[order], label="LSTM",    alpha=0.85)
    plt.xlabel("Test engine (sorted by true RUL)"); plt.ylabel("RUL (cycles)")
    plt.title("Test-set RUL — predicted vs actual")
    plt.legend(); plt.tight_layout()
    plt.savefig(RESULTS / "pred_vs_actual.png", dpi=140); plt.close()

    # Save a JSON summary
    summary = {
        "data_source": data_source,
        "n_train_engines": int(train_df_raw["unit_number"].nunique()),
        "n_test_engines": int(test_df_raw["unit_number"].nunique()),
        "window_size": window_size,
        "rul_cap": rul_cap,
        "informative_sensors": pre.informative_sensors_,
        "supervised": scoreboard.to_dict(orient="records"),
        "unsupervised": unsup_score.to_dict(orient="records"),
    }
    with open(RESULTS / "summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=float)

    # Pretty-print the scoreboard.
    print("\n========== Supervised Scoreboard ==========")
    print(scoreboard.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print("\n========== Unsupervised Scoreboard ==========")
    print(unsup_score.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    return summary


if __name__ == "__main__":
    main()
