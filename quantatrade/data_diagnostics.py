from __future__ import annotations

import pandas as pd

from .data_validation import clean_ohlcv
from .factors import factor_frame

ANOMALY_DATES = ("2025-03-18", "2026-01-15")


def zero_volume_flat_diagnostics(raw_frame: pd.DataFrame) -> list[dict]:
    """Compare the observed bars with the chosen omit policy for audit display."""
    retained, _ = clean_ohlcv(raw_frame, drop_zero_volume_flat=False)
    filtered, _ = clean_ohlcv(raw_frame, drop_zero_volume_flat=True)
    kept_factors = factor_frame(retained)
    filtered_factors = factor_frame(filtered)
    records = []
    for day in ANOMALY_DATES:
        date = pd.Timestamp(day)
        if date not in retained.index or date in filtered.index:
            continue
        previous_date = retained.index[retained.index < date][-1]
        following_dates = retained.index[retained.index > date]
        if not len(following_dates):
            following_date = None
            gwip_if_excluded = gwip_if_retained = None
        else:
            following_date = following_dates[0]
            gwip_if_excluded = float(filtered_factors.loc[following_date, "gap_pressure"])
            gwip_if_retained = float(kept_factors.loc[following_date, "gap_pressure"])
        records.append({
            "date": date,
            "obv_increment": float(kept_factors.loc[date, "obv"] - kept_factors.loc[previous_date, "obv"]),
            "atr_before": float(kept_factors.loc[previous_date, "atr"]),
            "atr_if_retained": float(kept_factors.loc[date, "atr"]),
            "gwip_on_row": float(kept_factors.loc[date, "gap_pressure"]),
            "following_date": following_date,
            "following_gwip_if_excluded": gwip_if_excluded,
            "following_gwip_if_retained": gwip_if_retained,
        })
    return records
