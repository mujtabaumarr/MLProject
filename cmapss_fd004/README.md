# RUL Prediction of Turbofan Engines on NASA C-MAPSS FD004

CS-245 Machine Learning — Spring 2026
Group: Mujtaba Umar, Shehryar, Iqrar ur Rehman
Institution: National University of Sciences and Technology

## Overview
This project predicts the **Remaining Useful Life (RUL)** of turbofan engines from the NASA C-MAPSS FD004 sub-dataset (six operating regimes, two fault modes, 248 train / 249 test engines).

Three models are implemented and compared:
1. **LSTM** (PyTorch) — sequence model on 30-cycle regime-normalized windows.
2. **XGBoost regressor** — rolling-window tabular features (mean / std / min / max / slope per sensor).
3. **KMeans + PCA** (unsupervised) — recovers the six operating regimes and discovers latent engine health stages.

## Project Structure
```
cmapss_fd004/
├── data/              # FD004 raw .txt files (user-supplied)
├── src/               # Modular Python source
│   ├── data_loader.py   # Load & RUL-label FD004
│   ├── preprocessing.py # Regime detection, normalization, windowing
│   ├── unsupervised.py  # KMeans + PCA pipeline
│   ├── xgb_model.py     # XGBoost regressor
│   ├── lstm_model.py    # PyTorch LSTM
│   ├── evaluation.py    # RMSE / MAE / NASA score / silhouette / DB
│   └── train_all.py     # End-to-end training & scoreboard
├── notebooks/         # End-to-end Jupyter notebook
├── results/           # Plots, scoreboard.csv, predictions
├── app/               # Streamlit demo
├── report/            # 10-15 page .docx report
└── slides/            # .pptx project presentation
```

## Quick Start
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Place the FD004 files in data/
#    train_FD004.txt, test_FD004.txt, RUL_FD004.txt

# 3. Run end-to-end pipeline
python -m src.train_all

# 4. Or open the notebook
jupyter notebook notebooks/cmapss_fd004_end_to_end.ipynb

# 5. Launch the demo
streamlit run app/streamlit_app.py
```

## Dataset
Download FD004 from the [NASA Open Data Portal — CMAPSS Jet Engine Simulated Data](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data). The zip contains all four sub-datasets; copy the three FD004 files into `data/`.

| File | Shape | Notes |
| --- | --- | --- |
| `train_FD004.txt` | 26-col, ~61 k rows | run-to-failure trajectories, 248 engines |
| `test_FD004.txt`  | 26-col, ~41 k rows | truncated trajectories, 249 engines |
| `RUL_FD004.txt`   | 1-col, 249 rows    | true RUL at the last observed cycle for each test engine |

## Metrics
- **RMSE / MAE** — standard regression error.
- **NASA CMAPSS score** — asymmetric score (penalises late predictions more).
- **Silhouette / Davies–Bouldin** — clustering quality.
