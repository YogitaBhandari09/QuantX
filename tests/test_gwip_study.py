from __future__ import annotations

import numpy as np
import pandas as pd

from quantatrade.config import SETTINGS
from scripts.gwip_study import (
    available_explorer_dates,
    causal_ema,
    forward_returns,
    gwip_buckets,
    split_permitted_prefix,
)


def test_forward_returns_do_not_extend_past_supplied_frame():
    close = pd.Series([100.0, 110.0, 121.0, 133.1, 146.41], index=pd.date_range("2020-01-01", periods=5))
    one_day = forward_returns(close, 1)
    two_day = forward_returns(close, 2)
    assert np.isclose(one_day.iloc[0], 0.10)
    assert np.isclose(two_day.iloc[0], 0.21)
    assert one_day.iloc[-1] != one_day.iloc[-1]
    assert two_day.iloc[-2:].isna().all()


def test_fixed_gwip_bucket_boundaries_are_inclusive_for_near_zero():
    values = pd.Series([-0.050001, -0.05, 0.0, 0.05, 0.050001])
    assert gwip_buckets(values).tolist() == ["Negative", "Near-Zero", "Near-Zero", "Near-Zero", "Positive"]


def test_causal_ema_at_a_date_is_unchanged_by_later_values():
    index = pd.date_range("2020-01-01", periods=6)
    original = pd.Series([0.1, -0.2, 0.4, 0.3, -0.1, 0.2], index=index)
    changed_future = original.copy()
    changed_future.loc[index[4]:] = [99.0, -99.0]
    original_ema = causal_ema(original, 3)
    future_changed_ema = causal_ema(changed_future, 3)
    assert np.allclose(original_ema.iloc[:4], future_changed_ema.iloc[:4])


def test_existing_60_20_boundaries_can_be_applied_to_bounded_prefix():
    cleaned_prefix = pd.DataFrame(
        {"Close": np.arange(987, dtype=float)},
        index=pd.date_range("2021-01-01", periods=987, freq="D"),
    )
    development, validation = split_permitted_prefix(cleaned_prefix, 1234, SETTINGS)
    assert len(development) == 740
    assert len(validation) == 247
    assert development.index[-1] < validation.index[0]
    assert validation.index[-1] == cleaned_prefix.index[-1]


def test_explorer_dates_require_ready_factors_and_exclude_final_holdout():
    start = pd.Timestamp("2025-12-18")
    dates = pd.date_range(start, periods=6, freq="D")
    factors = pd.DataFrame({"ready": [False, True, True, True, True, True]}, index=dates)
    permitted = available_explorer_dates(factors, pd.Timestamp("2025-12-23"))
    assert permitted == list(dates[1:5])
    assert all(date < pd.Timestamp("2025-12-23") for date in permitted)
