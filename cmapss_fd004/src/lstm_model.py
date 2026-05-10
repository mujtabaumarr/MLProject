"""
lstm_model.py
=============
PyTorch LSTM for RUL regression on 30-cycle regime-normalized windows.

Architecture (light, deliberately small for the project's compute budget):
    Input  : (batch, window=30, features)
    LSTM-1 : hidden=64,  dropout-0.2
    LSTM-2 : hidden=32,  dropout-0.2
    Dense  : 16 -> 1
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset


@dataclass
class LSTMConfig:
    hidden_1: int = 64
    hidden_2: int = 32
    dense: int = 16
    dropout: float = 0.2
    lr: float = 1e-3
    weight_decay: float = 1e-5
    batch_size: int = 256
    epochs: int = 25
    grad_clip: float = 1.0
    device: str = "cuda" if torch.cuda.is_available() else "cpu"


class RULLSTM(nn.Module):
    def __init__(self, n_features: int, cfg: LSTMConfig):
        super().__init__()
        self.lstm1 = nn.LSTM(n_features, cfg.hidden_1, batch_first=True)
        self.dropout1 = nn.Dropout(cfg.dropout)
        self.lstm2 = nn.LSTM(cfg.hidden_1, cfg.hidden_2, batch_first=True)
        self.dropout2 = nn.Dropout(cfg.dropout)
        self.fc1 = nn.Linear(cfg.hidden_2, cfg.dense)
        self.act = nn.ReLU()
        self.head = nn.Linear(cfg.dense, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h, _ = self.lstm1(x)
        h = self.dropout1(h)
        h, _ = self.lstm2(h)
        h = self.dropout2(h)
        last = h[:, -1, :]
        z = self.act(self.fc1(last))
        return self.head(z).squeeze(-1)


def train_lstm(X_train: np.ndarray, y_train: np.ndarray,
                X_val: np.ndarray | None = None, y_val: np.ndarray | None = None,
                cfg: LSTMConfig | None = None,
                verbose: bool = True
                ) -> Tuple[RULLSTM, dict]:
    cfg = cfg or LSTMConfig()
    device = torch.device(cfg.device)
    n_features = X_train.shape[-1]
    model = RULLSTM(n_features, cfg).to(device)

    X_t = torch.from_numpy(X_train).float()
    y_t = torch.from_numpy(y_train).float()
    train_dl = DataLoader(TensorDataset(X_t, y_t),
                          batch_size=cfg.batch_size, shuffle=True, drop_last=False)

    val_dl = None
    if X_val is not None and y_val is not None:
        Xv = torch.from_numpy(X_val).float()
        yv = torch.from_numpy(y_val).float()
        val_dl = DataLoader(TensorDataset(Xv, yv), batch_size=cfg.batch_size)

    opt = torch.optim.Adam(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    loss_fn = nn.MSELoss()

    history = {"train_loss": [], "val_loss": []}
    best_val = float("inf")
    best_state = None
    for epoch in range(cfg.epochs):
        model.train()
        running = 0.0
        n = 0
        for xb, yb in train_dl:
            xb = xb.to(device)
            yb = yb.to(device)
            opt.zero_grad()
            pred = model(xb)
            loss = loss_fn(pred, yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.grad_clip)
            opt.step()
            running += loss.item() * xb.size(0)
            n += xb.size(0)
        train_loss = running / max(n, 1)
        history["train_loss"].append(train_loss)

        val_loss = None
        if val_dl is not None:
            model.eval()
            with torch.no_grad():
                vr, vn = 0.0, 0
                for xb, yb in val_dl:
                    xb = xb.to(device); yb = yb.to(device)
                    pred = model(xb)
                    vr += loss_fn(pred, yb).item() * xb.size(0)
                    vn += xb.size(0)
                val_loss = vr / max(vn, 1)
                history["val_loss"].append(val_loss)
                if val_loss < best_val:
                    best_val = val_loss
                    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        if verbose:
            msg = f"Epoch {epoch+1:02d}/{cfg.epochs} | train_loss {train_loss:.3f}"
            if val_loss is not None:
                msg += f" | val_loss {val_loss:.3f}"
            print(msg)

    if best_state is not None:
        model.load_state_dict(best_state)

    return model, history


def predict_lstm(model: RULLSTM, X: np.ndarray, batch_size: int = 256, device: str | None = None) -> np.ndarray:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device)
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(X), batch_size):
            xb = torch.from_numpy(X[i:i + batch_size]).float().to(device)
            out.append(model(xb).cpu().numpy())
    return np.concatenate(out, axis=0) if out else np.zeros(0, dtype=np.float32)
