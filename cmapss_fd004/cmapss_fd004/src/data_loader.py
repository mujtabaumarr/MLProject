"""
data_loader.py
==============
Load NASA C-MAPSS FD004 raw text files into tidy pandas DataFrames and
attach the Remaining-Useful-Life (RUL) target.

CMAPSS file convention (space-separated, no header):
    col 0: unit_number     (engine id)
    col 1: time_in_cycles  (1, 2, 3, ...)
    col 2-4: op_setting_1..3
    col 5-25: sensor_1..21

The trailing two whitespace tokens on each line are blank — pandas drops
them automatically with `sep=r'\\s+'`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

OP_SETTING_COLS = [f"op_setting_{i}" for i in range(1, 4)]
SENSOR_COLS = [f"sensor_{i}" for i in range(1, 22)]
COLUMNS = ["unit_number", "time_in_cycles"] + OP_SETTING_COLS + SENSOR_COLS


def load_raw(data_dir: str | Path, subset: str = "FD004") -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Load the train / test / RUL files for one CMAPSS sub-dataset.

    Parameters
    ----------
    data_dir : path-like
        Directory containing the three text files.
    subset : str, default "FD004"
        Which sub-dataset to load.

    Returns
    -------
    train_df : DataFrame  (unit_number, time_in_cycles, op_setting_*, sensor_*)
    test_df  : DataFrame  (same schema, truncated trajectories)
    rul_test : Series     (true RUL at the *last observed* cycle of each test engine)
    """
    data_dir = Path(data_dir)
    train_path = data_dir / f"train_{subset}.txt"
    test_path = data_dir / f"test_{subset}.txt"
    rul_path = data_dir / f"RUL_{subset}.txt"

    for p in (train_path, test_path, rul_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing CMAPSS file: {p}")

    train_df = pd.read_csv(train_path, sep=r"\s+", header=None, names=COLUMNS, engine="python")
    test_df = pd.read_csv(test_path, sep=r"\s+", header=None, names=COLUMNS, engine="python")
    rul_test = pd.read_csv(rul_path, sep=r"\s+", header=None, names=["RUL"], engine="python")["RUL"]

    # Defensive cast — CMAPSS occasionally has the unit_number / time as int-strings.
    train_df["unit_number"] = train_df["unit_number"].astype(int)
    train_df["time_in_cycles"] = train_df["time_in_cycles"].astype(int)
    test_df["unit_number"] = test_df["unit_number"].astype(int)
    test_df["time_in_cycles"] = test_df["time_in_cycles"].astype(int)

    return train_df, test_df, rul_test


def add_rul_train(train_df: pd.DataFrame, cap: int | None = 125) -> pd.DataFrame:
    """Attach the RUL target to the training frame.

    For training engines we know the full run-to-failure length, so:
        RUL(unit, t) = max_cycle(unit) - t

    `cap` applies the standard piecewise-linear cap (Heimes 2008 / Babu 2016)
    that clips RUL at e.g. 125 — engines are assumed to be 'healthy' until
    that point. Pass cap=None to disable.
    """
    df = train_df.copy()
    max_cycles = df.groupby("unit_number")["time_in_cycles"].transform("max")
    df["RUL"] = max_cycles - df["time_in_cycles"]
    if cap is not None:
        df["RUL"] = df["RUL"].clip(upper=cap)
    return df


def add_rul_test(test_df: pd.DataFrame, rul_test: pd.Series, cap: int | None = 125) -> pd.DataFrame:
    """Attach the RUL target to *every* row of the test frame.

    The provided RUL value applies at the LAST observed cycle of each engine;
    earlier cycles have a proportionally larger RUL.  This matches the
    standard CMAPSS evaluation protocol.
    """
    df = test_df.copy()
    last_cycle = df.groupby("unit_number")["time_in_cycles"].transform("max")
    rul_at_last = df["unit_number"].map(rul_test.to_dict()) if isinstance(rul_test, dict) else \
                  df["unit_number"].map({i + 1: v for i, v in enumerate(rul_test)})
    df["RUL"] = (last_cycle - df["time_in_cycles"]) + rul_at_last
    if cap is not None:
        df["RUL"] = df["RUL"].clip(upper=cap)
    return df


def make_synthetic_fd004(out_dir: str | Path,
                          n_train_engines: int = 30,
                          n_test_engines: int = 30,
                          rng_seed: int = 0) -> None:
    """Generate a small FD004-shaped surrogate so the pipeline is runnable
    end-to-end before the real data lands. Drop the three real .txt files
    into `data/` and the loader will pick those up automatically — this
    function is purely for local validation."""
    rng = np.random.default_rng(rng_seed)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Six operating regimes (alt, mach, TRA) — matching the FD004 catalogue.
    regimes = np.array([
        [  0.0,  0.0,  100.0],
        [ 10.0,  0.25,  100.0],
        [ 20.0,  0.7,   100.0],
        [ 25.0,  0.62,  60.0 ],
        [ 35.0,  0.84,  100.0],
        [ 42.0,  0.84,  100.0],
    ])

    def _make_split(n_engines: int, truncate: bool) -> Tuple[pd.DataFrame, np.ndarray]:
        rows = []
        true_rul_at_end = np.zeros(n_engines, dtype=int)
        for eng in range(1, n_engines + 1):
            life = int(rng.integers(180, 360))
            cycles = np.arange(1, life + 1)
            # Sample regimes per cycle.
            regime_idx = rng.integers(0, 6, size=life)
            ops = regimes[regime_idx] + rng.normal(0, 0.05, size=(life, 3))

            # 21 sensor signals — degrade roughly linearly with optional regime offset.
            health = (cycles / life)              # 0 -> 1
            base = rng.normal(500, 50, size=21)
            slope = rng.normal(0.0, 5.0, size=21)
            slope[[0, 4, 5, 9, 15, 17]] = 0.0     # constant sensors (FD004 has these)
            sensors = (
                base[None, :]
                + slope[None, :] * health[:, None]
                + (regime_idx[:, None] % 6) * rng.normal(0.5, 0.1, size=(life, 21))
                + rng.normal(0, 0.5, size=(life, 21))
            )

            if truncate:
                cut = int(rng.integers(life // 4, life - 5))
                cycles = cycles[:cut]
                ops = ops[:cut]
                sensors = sensors[:cut]
                true_rul_at_end[eng - 1] = max(life - cut, 0)

            block = np.column_stack([
                np.full(len(cycles), eng),
                cycles,
                ops,
                sensors,
            ])
            rows.append(block)

        df = pd.DataFrame(np.vstack(rows), columns=COLUMNS)
        df["unit_number"] = df["unit_number"].astype(int)
        df["time_in_cycles"] = df["time_in_cycles"].astype(int)
        return df, true_rul_at_end

    train_df, _ = _make_split(n_train_engines, truncate=False)
    test_df, rul_at_end = _make_split(n_test_engines, truncate=True)

    # CMAPSS files are space-separated with two trailing blank columns.
    fmt_cols = COLUMNS

    def _save(df: pd.DataFrame, path: Path) -> None:
        with open(path, "w") as f:
            for _, r in df.iterrows():
                vals = [str(int(r["unit_number"])), str(int(r["time_in_cycles"]))]
                vals += [f"{r[c]:.4f}" for c in fmt_cols[2:]]
                # CMAPSS uses "x x \n" — trailing two spaces.
                f.write(" ".join(vals) + "  \n")

    _save(train_df, out_dir / "train_FD004.txt")
    _save(test_df, out_dir / "test_FD004.txt")
    np.savetxt(out_dir / "RUL_FD004.txt", rul_at_end.astype(int), fmt="%d")
