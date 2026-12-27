from __future__ import annotations

import numpy as np
import pandas as pd
from .config import SETTINGS, Settings

from .indicators import indicators

FACTOR_NAMES = ["trend", "momentum", "volume_accumulation", "volatility_regime", "gap_pressure"]


def factor_frame(data: pd.DataFrame, settings: Settings = SETTINGS) -> pd.DataFrame:
    x = indicators(data, settings)
    atr = x.atr.replace(0, np.nan)
    x["trend"] = np.tanh((x.ema20 - x.ema50) / atr)
    x["momentum"] = np.tanh(x.roc20 / settings.momentum_scale)
    denominator = settings.volume_period * x.Volume.rolling(settings.volume_period, min_periods=settings.volume_period).mean()
    x["obv_change"] = x.obv - x.obv.shift(settings.volume_period)
    x["volume_mean"] = x.Volume.rolling(settings.volume_period, min_periods=settings.volume_period).mean()
    x["volume_accumulation"] = np.tanh(x.obv_change / denominator.replace(0, np.nan))
    x["volatility_regime"] = 1 - 2 * x.vol_percentile
    prev_atr = x.atr.shift(1).replace(0, np.nan)
    x["gap_magnitude_atr"] = (x.Open - x.Close.shift(1)).abs() / prev_atr
    x["intraday_pressure_atr"] = (x.Close - x.Open) / prev_atr
    x["gap_pressure"] = np.tanh(x.gap_magnitude_atr) * np.tanh(x.intraday_pressure_atr)
    weights = pd.Series(settings.factor_weights, index=FACTOR_NAMES, dtype=float)
    if len(weights) != len(FACTOR_NAMES) or (weights < 0).any() or weights.sum() <= 0:
        raise ValueError("Factor weights must be five non-negative values with a positive sum")
    x["score"] = x[FACTOR_NAMES].mul(weights, axis=1).sum(axis=1, min_count=len(FACTOR_NAMES)) / weights.sum()
    x["ready"] = x[FACTOR_NAMES].notna().all(axis=1)
    return x


def factor_explanations(row: pd.Series) -> dict[str, str]:
    if not bool(row.get("ready", False)):
        return {name: "Insufficient trailing history." for name in FACTOR_NAMES}
    return {
        "trend": f"EMA{SETTINGS.ema_fast_period} vs EMA{SETTINGS.ema_slow_period}, ATR-scaled: {row.trend:+.2f} ({'up' if row.trend > 0 else 'down' if row.trend < 0 else 'flat'} trend).",
        "momentum": f"{SETTINGS.momentum_period}-session ROC: {row.roc20:+.1%}; bounded score {row.momentum:+.2f}.",
        "volume_accumulation": f"{SETTINGS.volume_period}-session OBV change normalized by typical volume: {row.volume_accumulation:+.2f}.",
        "volatility_regime": f"ATR{SETTINGS.atr_period}/close percentile {row.vol_percentile:.0%}; score {row.volatility_regime:+.2f}.",
        "gap_pressure": f"Gap {row.gap_magnitude_atr:.2f} ATR; intraday pressure {row.intraday_pressure_atr:+.2f} ATR; GWIP score {row.gap_pressure:+.2f}.",
    }
