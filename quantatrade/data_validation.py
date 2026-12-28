from __future__ import annotations

import numpy as np
import pandas as pd

REQUIRED = ["Open", "High", "Low", "Close", "Volume"]


def clean_ohlcv(frame: pd.DataFrame, drop_zero_volume_flat: bool = True) -> tuple[pd.DataFrame, dict[str, int]]:
    """Validate, normalize and sort OHLCV without inventing prices."""
    df = frame.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]) for c in df.columns]
    df.columns = [str(c).strip().title() for c in df.columns]
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df.pop("Date"), errors="coerce")
        df = df.set_index("Date")
    df.index = pd.to_datetime(df.index, errors="coerce")
    df.index.name = "Date"
    missing_columns = [c for c in REQUIRED if c not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing OHLCV columns: {', '.join(missing_columns)}")
    df = df[REQUIRED].apply(pd.to_numeric, errors="coerce")
    counts = {"invalid_dates": int(df.index.isna().sum()), "duplicate_dates": int(df.index.duplicated(keep="last").sum())}
    df = df.loc[~df.index.isna()].sort_index()
    df = df.loc[~df.index.duplicated(keep="last")]
    before = len(df)
    df = df.dropna(subset=REQUIRED)
    counts["rows_dropped_missing"] = before - len(df)
    valid = np.isfinite(df[REQUIRED]).all(axis=1)
    valid &= (df["Open"] > 0) & (df["High"] > 0) & (df["Low"] > 0) & (df["Close"] > 0) & (df["Volume"] >= 0)
    valid &= (df["High"] >= df[["Open", "Close", "Low"]].max(axis=1))
    valid &= (df["Low"] <= df[["Open", "Close", "High"]].min(axis=1))
    counts["rows_dropped_invalid_ohlc"] = int((~valid).sum())
    df = df.loc[valid]
    flat_zero_volume = (df["Volume"] == 0) & (df[REQUIRED[:4]].nunique(axis=1) == 1)
    counts["rows_dropped_zero_volume_flat"] = int(flat_zero_volume.sum())
    if drop_zero_volume_flat:
        df = df.loc[~flat_zero_volume]
    if df.empty:
        raise ValueError("No valid OHLCV rows remain after cleaning")
    return df, counts
