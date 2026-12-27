from __future__ import annotations

import numpy as np
import pandas as pd
from .config import SETTINGS, Settings


def indicators(data: pd.DataFrame, settings: Settings = SETTINGS) -> pd.DataFrame:
    x = data.copy()
    prev_close = x.Close.shift(1)
    tr = pd.concat([(x.High - x.Low), (x.High - prev_close).abs(), (x.Low - prev_close).abs()], axis=1).max(axis=1)
    x["atr"] = tr.ewm(alpha=1 / settings.atr_period, min_periods=settings.atr_period, adjust=False).mean()
    x["ema20"] = x.Close.ewm(span=settings.ema_fast_period, min_periods=settings.ema_fast_period, adjust=False).mean()
    x["ema50"] = x.Close.ewm(span=settings.ema_slow_period, min_periods=settings.ema_slow_period, adjust=False).mean()
    x["roc20"] = x.Close.pct_change(settings.momentum_period)
    signed_volume = np.sign(x.Close.diff()).fillna(0) * x.Volume
    x["obv"] = signed_volume.cumsum()
    x["volatility"] = x.atr / x.Close
    x["vol_percentile"] = x.volatility.rolling(settings.volatility_lookback, min_periods=settings.volatility_min_periods).rank(pct=True)
    return x
