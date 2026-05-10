"""
streamlit_app.py
================
Bonus interactive demo. The user uploads a CSV containing a sensor window
(rows = cycles, columns = unit_number, time_in_cycles, op_setting_1..3,
sensor_1..21), and the app returns a predicted RUL using either the
trained XGBoost or LSTM model.

Run:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

# Make the project root importable regardless of where streamlit is run from.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_loader import COLUMNS, OP_SETTING_COLS, SENSOR_COLS
from src.preprocessing import FD004Preprocessor
from src.lstm_model import RULLSTM, LSTMConfig, predict_lstm
from src.xgb_model import predict_xgb

RESULTS = ROOT / "results"

st.set_page_config(page_title="C-MAPSS FD004 RUL Demo", page_icon="✈", layout="wide")
st.title("✈  Turbofan RUL Predictor — NASA C-MAPSS FD004")
st.caption(
    "CS-245 Machine Learning · Spring 2026 · Mujtaba Umar, Shehryar, Iqrar ur Rehman"
)


@st.cache_resource
def load_artifacts():
    """Load preprocessor + both models if they exist on disk."""
    pre_path = RESULTS / "preprocessor.joblib"
    xgb_path = RESULTS / "xgb_model.joblib"
    lstm_path = RESULTS / "lstm_model.pt"

    if not pre_path.exists():
        return None, None, None, "Preprocessor not found. Run `python -m src.train_all` first."

    pre: FD004Preprocessor = joblib.load(pre_path)
    xgb = joblib.load(xgb_path) if xgb_path.exists() else None

    lstm = None
    if lstm_path.exists():
        import torch

        ck = torch.load(lstm_path, map_location="cpu")
        cfg = LSTMConfig(device="cpu")
        lstm = RULLSTM(n_features=ck["n_features"], cfg=cfg)
        lstm.load_state_dict(ck["state_dict"])
        lstm.eval()
    return pre, xgb, lstm, None


pre, xgb, lstm, err = load_artifacts()
if err:
    st.error(err)
    st.stop()

# ----- Sidebar ----- #
st.sidebar.header("Model")
choices = []
if xgb is not None:
    choices.append("XGBoost")
if lstm is not None:
    choices.append("LSTM")
if not choices:
    st.error("No trained model artifacts found in `results/`. Run `python -m src.train_all`.")
    st.stop()

model_choice = st.sidebar.radio("Predict with", choices, index=len(choices) - 1)

st.sidebar.header("Data")
default_demo = st.sidebar.checkbox("Use random demo engine from synthetic FD004", value=True)


# ----- Helpers ----- #
def template_csv() -> bytes:
    """A 30-cycle CSV the user can fill in manually."""
    rows = pd.DataFrame(np.zeros((30, len(COLUMNS))), columns=COLUMNS)
    rows["unit_number"] = 1
    rows["time_in_cycles"] = np.arange(1, 31)
    return rows.to_csv(index=False).encode()


def random_demo_window() -> pd.DataFrame:
    """Generate one demo engine window so the user can hit Predict immediately."""
    from src.data_loader import make_synthetic_fd004
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        make_synthetic_fd004(tmp, n_train_engines=1, n_test_engines=1, rng_seed=int(np.random.randint(0, 1_000_000)))
        from src.data_loader import load_raw, add_rul_test

        _, test_df, rul_test = load_raw(tmp, "FD004")
        test_df = add_rul_test(test_df, rul_test, cap=125)
        # Keep one engine, last 30 cycles.
        u = test_df["unit_number"].iloc[0]
        eng = test_df[test_df["unit_number"] == u].sort_values("time_in_cycles")
        if len(eng) >= 30:
            eng = eng.iloc[-30:]
        return eng[COLUMNS + ["RUL"]].reset_index(drop=True)


# ----- Main panel ----- #
col1, col2 = st.columns([1, 1])
with col1:
    st.subheader("Input window")
    if default_demo:
        if st.button("🔄 Generate a fresh demo window", use_container_width=True):
            st.session_state["window_df"] = random_demo_window()
        if "window_df" not in st.session_state:
            st.session_state["window_df"] = random_demo_window()
        window_df: pd.DataFrame = st.session_state["window_df"]
        st.dataframe(window_df, use_container_width=True, height=320)
    else:
        st.download_button(
            "Download a 30-row CSV template",
            data=template_csv(),
            file_name="cmapss_window_template.csv",
        )
        upload = st.file_uploader("Upload a sensor window CSV", type=["csv", "txt"])
        if upload is None:
            st.info("Upload a CSV (≥30 rows) with the C-MAPSS columns to predict.")
            st.stop()
        try:
            window_df = pd.read_csv(upload)
        except Exception as e:
            st.error(f"Could not parse CSV: {e}")
            st.stop()
        missing = set(COLUMNS) - set(window_df.columns)
        if missing:
            st.error(f"Missing required columns: {sorted(missing)}")
            st.stop()
        st.dataframe(window_df.tail(40), use_container_width=True, height=320)

with col2:
    st.subheader(f"Prediction — {model_choice}")
    if window_df.empty:
        st.warning("Empty window")
        st.stop()

    # Preprocess: regime label + per-regime z-score using stored stats.
    proc = pre.transform(window_df)

    if model_choice == "XGBoost":
        # Need to attach a dummy RUL column for build_tabular_features (the function
        # tries to read it but tolerates absence with target_col not in columns).
        Xfeat, _, _ = pre.build_tabular_features(proc, target_col="__none__", keep_last_only=True)
        pred = float(predict_xgb(xgb, Xfeat)[-1])
    else:  # LSTM
        Xseq, _, _ = pre.build_sequences(proc, target_col="__none__", keep_last_only=True)
        if Xseq.size == 0:
            st.error("Sequence is too short for the configured window.")
            st.stop()
        pred = float(predict_lstm(lstm, Xseq, batch_size=1, device="cpu")[-1])

    pred = max(pred, 0.0)
    st.metric(label="Predicted RUL (cycles)", value=f"{pred:.1f}")

    if "RUL" in window_df.columns:
        true_rul = float(window_df["RUL"].iloc[-1])
        st.metric(label="Reference RUL (this row)", value=f"{true_rul:.1f}",
                  delta=f"{pred - true_rul:+.1f} vs reference")

    # Plot the regime-normalized sensor traces of the window.
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 3.5))
    for c in pre.informative_sensors_[:6]:
        ax.plot(proc[c].values, label=c)
    ax.set_xlabel("cycle (within window)"); ax.set_ylabel("regime-normalized value")
    ax.set_title("Top 6 sensor traces (regime-normalized)")
    ax.legend(fontsize=7, ncol=2)
    st.pyplot(fig, use_container_width=True)

st.markdown("---")
st.caption(
    "Tip: re-train the models with `python -m src.train_all` after dropping the real "
    "FD004 .txt files into `data/`. The Streamlit app loads from `results/` automatically."
)
