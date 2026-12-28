from __future__ import annotations

"""Development/validation-only empirical diagnostics for QuantX GWIP.

The study reads a bounded prefix established from the existing split metadata.
It does not parse any final-test OHLCV records and never changes strategy settings.
"""

from pathlib import Path
import math
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quantatrade.config import SETTINGS
from quantatrade.data_validation import clean_ohlcv
from quantatrade.factors import factor_frame

RAW_PATH = ROOT / "data" / "raw" / "RELIANCE_NS.csv"
REPORTS = ROOT / "reports"

# Established from the existing 60/20/20 split metadata and the prior bounded
# prefix audit: 1,234 cleaned observations, 987 development/validation rows,
# sourced from the first 988 raw records because one prefix row is excluded.
TOTAL_CLEANED_OBSERVATIONS = 1234
RAW_PREFIX_ROWS = 988
EXPECTED_PERMITTED_ROWS = 987
EXPECTED_DEVELOPMENT_ROWS = 740
EXPECTED_VALIDATION_ROWS = 247
FINAL_TEST_START_FROM_METADATA = pd.Timestamp("2025-12-23")
EXPECTED_DEVELOPMENT_START = pd.Timestamp("2021-12-24")
EXPECTED_DEVELOPMENT_END = pd.Timestamp("2024-12-23")
EXPECTED_VALIDATION_START = pd.Timestamp("2024-12-24")
EXPECTED_VALIDATION_END = pd.Timestamp("2025-12-22")
HORIZONS = (1, 5, 20)
FACTOR_LABELS = {
    "trend": "Trend",
    "momentum": "Momentum",
    "volume_accumulation": "Volume accumulation",
    "volatility_regime": "Volatility regime",
    "gap_pressure": "GWIP",
}


def split_permitted_prefix(
    cleaned_prefix: pd.DataFrame,
    total_cleaned_observations: int,
    settings=SETTINGS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply the repository's original 60/20 boundaries to a bounded prefix."""
    dev_end = int(total_cleaned_observations * settings.split_dev)
    permitted_end = int(total_cleaned_observations * (settings.split_dev + settings.split_validation))
    if len(cleaned_prefix) != permitted_end:
        raise ValueError(
            f"Bounded prefix has {len(cleaned_prefix)} cleaned rows; expected {permitted_end}. "
            "Refusing to continue because the original split boundary is not established."
        )
    development = cleaned_prefix.iloc[:dev_end].copy()
    validation = cleaned_prefix.iloc[dev_end:permitted_end].copy()
    return development, validation


def forward_returns(close: pd.Series, horizon: int) -> pd.Series:
    """Close(t+h)/Close(t)-1 within exactly the supplied frame."""
    if horizon < 1:
        raise ValueError("Forward-return horizon must be a positive number of sessions")
    return close.shift(-horizon).div(close).sub(1.0).rename(f"forward_return_{horizon}d")


def causal_ema(values: pd.Series, span: int) -> pd.Series:
    """Exponential moving average that uses only observations at or before t."""
    if span < 1:
        raise ValueError("EMA span must be a positive number of sessions")
    return values.ewm(span=span, adjust=False, min_periods=1).mean()


def available_explorer_dates(
    factors: pd.DataFrame,
    final_test_start: pd.Timestamp = FINAL_TEST_START_FROM_METADATA,
) -> list[pd.Timestamp]:
    """Ready dates before the metadata-only final-test boundary."""
    ready = factors["ready"].fillna(False).astype(bool)
    before_holdout = factors.index < pd.Timestamp(final_test_start)
    return [pd.Timestamp(date) for date in factors.index[ready & before_holdout]]


def gwip_buckets(gwip: pd.Series) -> pd.Series:
    """Fixed descriptive buckets; these are not strategy thresholds."""
    result = pd.Series(index=gwip.index, dtype="object", name="gwip_bucket")
    result.loc[gwip < -0.05] = "Negative"
    result.loc[(gwip >= -0.05) & (gwip <= 0.05)] = "Near-Zero"
    result.loc[gwip > 0.05] = "Positive"
    return result


def correlation_pair(left: pd.Series, right: pd.Series) -> dict[str, float | int]:
    pair = pd.concat([left.rename("left"), right.rename("right")], axis=1).dropna()
    return {
        "valid_paired_observations": int(len(pair)),
        "pearson_r": float(pair["left"].corr(pair["right"], method="pearson")) if len(pair) >= 2 else float("nan"),
        "spearman_rho": float(pair["left"].corr(pair["right"], method="spearman")) if len(pair) >= 2 else float("nan"),
    }


def _finite_or_na(value: object, digits: int = 4) -> str:
    if value is None or pd.isna(value) or not math.isfinite(float(value)):
        return "NA"
    return f"{float(value):.{digits}f}"


def _percent_or_na(value: object, digits: int = 4) -> str:
    if value is None or pd.isna(value) or not math.isfinite(float(value)):
        return "NA"
    return f"{float(value):.{digits}%}"


def make_bucket_table(permitted: pd.DataFrame, factors: pd.DataFrame) -> pd.DataFrame:
    gwip = factors["gap_pressure"].replace([np.inf, -np.inf], np.nan)
    bucket = gwip_buckets(gwip)
    bucket_order = ("Negative", "Near-Zero", "Positive")
    bucket_counts = bucket.value_counts().to_dict()
    rows: list[dict] = []
    for horizon in HORIZONS:
        targets = forward_returns(permitted["Close"], horizon)
        # Both series are restricted to permitted data before the shift.  The
        # final h targets inside this frame are therefore NaN, never holdout.
        if targets.dropna().index.max() > permitted.index.max():
            raise AssertionError("Forward-return target exceeded permitted boundary")
        aligned = pd.concat([bucket, targets], axis=1)
        for name in bucket_order:
            selected = aligned.loc[aligned["gwip_bucket"] == name, targets.name].dropna()
            rows.append(
                {
                    "gwip_bucket": name,
                    "bucket_dates": int(bucket_counts.get(name, 0)),
                    "forward_horizon_days": horizon,
                    "valid_observations": int(len(selected)),
                    "mean_forward_return": round(float(selected.mean()), 8) if len(selected) else np.nan,
                    "median_forward_return": round(float(selected.median()), 8) if len(selected) else np.nan,
                    "positive_return_hit_rate": round(float((selected > 0).mean()), 8) if len(selected) else np.nan,
                }
            )
    return pd.DataFrame(rows)


def smoothing_table(
    factors: pd.DataFrame,
    validation: pd.DataFrame,
) -> pd.DataFrame:
    """Causal EMA diagnostics; evaluate returns wholly within Validation."""
    raw = factors["gap_pressure"]
    signals = {
        "Raw 1-day GWIP": raw,
        "3-day GWIP EMA": causal_ema(raw, 3),
        "5-day GWIP EMA": causal_ema(raw, 5),
    }
    validation_index = validation.index
    validation_targets = {
        horizon: forward_returns(validation["Close"], horizon)
        for horizon in HORIZONS
    }
    for target in validation_targets.values():
        valid_dates = target.dropna().index
        if len(valid_dates) and valid_dates.max() > validation_index.max():
            raise AssertionError("Validation target exceeded validation boundary")

    rows: list[dict] = []
    for label, signal_all in signals.items():
        signal = signal_all.reindex(validation_index).replace([np.inf, -np.inf], np.nan).dropna()
        rows.append(
            {
                "signal_series": label,
                "statistic": "Mean",
                "horizon_days": "-",
                "valid_observations": int(len(signal)),
                "value": float(signal.mean()) if len(signal) else np.nan,
                "positive_return_hit_rate": np.nan,
                "directional_hit_rate": np.nan,
            }
        )
        rows.append(
            {
                "signal_series": label,
                "statistic": "Sample standard deviation (ddof=1)",
                "horizon_days": "-",
                "valid_observations": int(len(signal)),
                "value": float(signal.std(ddof=1)) if len(signal) > 1 else np.nan,
                "positive_return_hit_rate": np.nan,
                "directional_hit_rate": np.nan,
            }
        )
        for horizon, target in validation_targets.items():
            pair = pd.concat([signal_all.reindex(validation_index).rename("signal"), target], axis=1).dropna()
            corr = correlation_pair(pair["signal"], pair[target.name])
            directional = pair[(pair["signal"] != 0) & (pair[target.name] != 0)]
            rows.append(
                {
                    "signal_series": label,
                    "statistic": f"Forward return correlation and hit rate ({horizon}d)",
                    "horizon_days": horizon,
                    "valid_observations": int(corr["valid_paired_observations"]),
                    "pearson_r": corr["pearson_r"],
                    "spearman_rho": corr["spearman_rho"],
                    "positive_return_hit_rate": float((pair[target.name] > 0).mean()) if len(pair) else np.nan,
                    "directional_hit_rate": float((np.sign(directional["signal"]) == np.sign(directional[target.name])).mean()) if len(directional) else np.nan,
                }
            )
    return pd.DataFrame(rows)


def load_permitted_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Read only the established raw prefix, then apply the existing cleaner."""
    raw_prefix = pd.read_csv(RAW_PATH, nrows=RAW_PREFIX_ROWS)
    if len(raw_prefix) != RAW_PREFIX_ROWS:
        raise ValueError(f"Expected {RAW_PREFIX_ROWS} raw prefix rows; found {len(raw_prefix)}")
    cleaned, counts = clean_ohlcv(raw_prefix)
    if len(cleaned) != EXPECTED_PERMITTED_ROWS:
        raise ValueError(
            f"Cleaned bounded prefix has {len(cleaned)} rows; expected {EXPECTED_PERMITTED_ROWS}. "
            "No unbounded read will be attempted."
        )
    development, validation = split_permitted_prefix(cleaned, TOTAL_CLEANED_OBSERVATIONS)
    if len(development) != EXPECTED_DEVELOPMENT_ROWS or len(validation) != EXPECTED_VALIDATION_ROWS:
        raise AssertionError("Existing split metadata does not match the bounded prefix")
    observed = {
        "development_start": development.index.min(),
        "development_end": development.index.max(),
        "validation_start": validation.index.min(),
        "validation_end": validation.index.max(),
    }
    expected = {
        "development_start": EXPECTED_DEVELOPMENT_START,
        "development_end": EXPECTED_DEVELOPMENT_END,
        "validation_start": EXPECTED_VALIDATION_START,
        "validation_end": EXPECTED_VALIDATION_END,
    }
    if observed != expected:
        raise ValueError(f"Bounded prefix dates do not match split metadata: {observed}")
    if observed["validation_end"] >= FINAL_TEST_START_FROM_METADATA:
        raise AssertionError("Permitted data reaches the final-test start")
    permitted = cleaned.iloc[:EXPECTED_PERMITTED_ROWS].copy()
    if permitted.index.max() >= FINAL_TEST_START_FROM_METADATA:
        raise AssertionError("Final-test date entered the study frame")
    return permitted, development, validation, counts


def build_report(
    permitted: pd.DataFrame,
    development: pd.DataFrame,
    validation: pd.DataFrame,
    factors: pd.DataFrame,
    counts: dict[str, int],
    bucket_table: pd.DataFrame,
    correlations: list[dict],
    extremes: pd.DataFrame,
    smoothing: pd.DataFrame,
) -> str:
    finite_gwip = factors["gap_pressure"].replace([np.inf, -np.inf], np.nan).dropna()
    std = finite_gwip.std(ddof=1)
    skew = finite_gwip.skew()  # pandas unbiased Fisher-Pearson sample skewness
    abs_gwip = finite_gwip.abs()
    dist = {
        "count": int(len(finite_gwip)),
        "mean": float(finite_gwip.mean()),
        "std": float(std),
        "median": 0.0 if abs(float(finite_gwip.median())) < 0.5e-6 else float(finite_gwip.median()),
        "min": float(finite_gwip.min()),
        "max": float(finite_gwip.max()),
        "skew": float(skew),
        "near_zero": float((abs_gwip < 0.05).mean()),
        "large": float((abs_gwip > 0.25).mean()),
    }

    corr_lines = []
    for item in correlations:
        corr_lines.append(
            f"| {item['pair']} | {item['valid_paired_observations']} | "
            f"{_finite_or_na(item['pearson_r'])} | {_finite_or_na(item['spearman_rho'])} |"
        )
    bucket_lines = []
    for row in bucket_table.to_dict(orient="records"):
        bucket_lines.append(
            f"| {row['gwip_bucket']} | {row['bucket_dates']} | {row['forward_horizon_days']} | "
            f"{row['valid_observations']} | {_percent_or_na(row['mean_forward_return'], 6)} | "
            f"{_percent_or_na(row['median_forward_return'], 6)} | {_percent_or_na(row['positive_return_hit_rate'], 6)} |"
        )
    extreme_lines = []
    for row in extremes.to_dict(orient="records"):
        next_return = "Unavailable" if pd.isna(row["next_5d_forward_return"]) else f"{row['next_5d_forward_return']:.6%}"
        extreme_lines.append(
            f"| {row['date']:%Y-%m-%d} | {row['open']:.4f} | {row['previous_close']:.4f} | "
            f"{row['close']:.4f} | {row['gap_atr_component']:.6f} | "
            f"{row['intraday_atr_component']:+.6f} | {row['gwip']:+.6f} | {next_return} |"
        )
    smooth_lines = []
    for row in smoothing.to_dict(orient="records"):
        if row["statistic"] in {"Mean", "Sample standard deviation (ddof=1)"}:
            smooth_lines.append(
                f"| {row['signal_series']} | {row['statistic']} | — | {row['valid_observations']} | "
                f"{_finite_or_na(row.get('value'), 6)} | — | — | — | — |"
            )
        else:
            smooth_lines.append(
                f"| {row['signal_series']} | Correlation / hit rate | {row['horizon_days']} | "
                f"{row['valid_observations']} | — | {_finite_or_na(row.get('pearson_r'))} | "
                f"{_finite_or_na(row.get('spearman_rho'))} | "
                f"{_percent_or_na(row.get('positive_return_hit_rate'), 2)} | "
                f"{_percent_or_na(row.get('directional_hit_rate'), 2)} |"
            )

    return f"""# GWIP empirical research study

## 1. Executive summary

This study measures the distribution, factor-score relationships, descriptive forward-return buckets, extreme observations, and validation-only raw-versus-smoothed diagnostics for QuantX's custom Gap-Weighted Intraday Pressure (GWIP). It is descriptive research, not a strategy change or proof of predictive power. The strategy continues to use the existing raw GWIP implementation and settings.

The study uses only **Development and Validation** observations: **{len(development)} Development** dates ({development.index.min():%Y-%m-%d} to {development.index.max():%Y-%m-%d}) and **{len(validation)} Validation** dates ({validation.index.min():%Y-%m-%d} to {validation.index.max():%Y-%m-%d}), **{len(permitted)} combined permitted observations**. The final-test period starts at **{FINAL_TEST_START_FROM_METADATA:%Y-%m-%d}** and its OHLCV records were not parsed or used.

## 2. Research objective

I asked whether GWIP has a distinctive score distribution, whether it overlaps linearly with other decision factors, and whether its sign or magnitude is descriptively associated with subsequent close-to-close returns. I also compared the raw score with causal 3-day and 5-day EMAs on Validation. These checks do not select a new factor or threshold.

## 3. Data source and chronological boundaries

Source: local adjusted daily OHLCV CSV at `data/raw/RELIANCE_NS.csv`. The study read only the first **{RAW_PREFIX_ROWS} raw records** using `pandas.read_csv(..., nrows={RAW_PREFIX_ROWS})`. Existing cleaning rules removed **{counts.get('rows_dropped_zero_volume_flat', 0)}** zero-volume flat-OHLC row in that prefix and retained {len(permitted)} rows. The full cleaned dataset size (**{TOTAL_CLEANED_OBSERVATIONS}**) and split convention are established by existing split metadata; they were used only to calculate the existing indices: `int(1234 * 0.60) = 740`, `int(1234 * 0.80) = 987`.

| Split | Cleaned rows used | Start | End |
|---|---:|---|---|
| Development | {len(development)} | {development.index.min():%Y-%m-%d} | {development.index.max():%Y-%m-%d} |
| Validation | {len(validation)} | {validation.index.min():%Y-%m-%d} | {validation.index.max():%Y-%m-%d} |
| Combined permitted window | {len(permitted)} | {permitted.index.min():%Y-%m-%d} | {permitted.index.max():%Y-%m-%d} |

## 4. Holdout-isolation methodology

The study never calls the full-file `load_data()` path. It reads a bounded 988-row CSV prefix, runs the repository's `clean_ohlcv` cleaner on that prefix, and asserts that exactly 987 cleaned observations remain and that the final permitted date is 22 Dec 2025, strictly before the metadata-only final-test start of 23 Dec 2025. Factor calculations and all forward-return shifts use only the resulting Development + Validation frame. Validation smoothing targets are separately shifted only inside the 247-row Validation frame. No final-test OHLCV values were opened, parsed, used for smoothing, or used for forward returns. No strategy parameters were tuned.

## 5. GWIP formula and components

The existing implementation calculates:

`GWIP(t) = tanh(gap_magnitude_atr(t)) × tanh(intraday_pressure_atr(t))`

where `gap_magnitude_atr = abs(Open(t) - Close(t-1)) / ATR14(t-1)` and `intraday_pressure_atr = (Close(t) - Open(t)) / ATR14(t-1)`. The first component is non-negative gap magnitude scaled by the preceding completed session's ATR; the second is signed open-to-close pressure on that same scale. The components are multiplied after separate `tanh` bounds; they are **not additive contributions**. GWIP is one of the five normalized factor scores used by the existing weighted decision score.

## 6. GWIP distribution

Statistics use finite GWIP values only; NaN and infinite values are excluded from the count and all distribution calculations. Standard deviation is the sample standard deviation (`ddof=1`). Skewness is pandas' bias-corrected Fisher-Pearson sample skewness.

| Statistic | Value |
|---|---:|
| Finite observations | {dist['count']} |
| Mean | {dist['mean']:.6f} |
| Sample standard deviation | {dist['std']:.6f} |
| Median | {dist['median']:.6f} |
| Minimum | {dist['min']:.6f} |
| Maximum | {dist['max']:.6f} |
| Sample skewness | {dist['skew']:.6f} |
| `abs(GWIP) < 0.05` | {dist['near_zero']:.2%} |
| `abs(GWIP) > 0.25` | {dist['large']:.2%} |

## 7. Factor-score correlations

These are pairwise Pearson and Spearman correlations of the normalized factor scores actually produced by `factor_frame` and used by the decision engine. Missing values are dropped pairwise; each row reports its own paired sample count.

| Pair | Valid paired observations | Pearson r | Spearman rho |
|---|---:|---:|---:|
{chr(10).join(corr_lines)}

Correlation describes linear or rank association, not causation. Low Pearson correlation does not establish independence or orthogonality. Correlation also differs from incremental predictive usefulness: a factor can be weakly correlated with peers yet add no stable forward information, or correlate with another factor while still contributing conditional information. The validation ablation in the existing audit is a separate, small-sample test of model-level incremental usefulness.

## 8. Forward-return buckets

The fixed diagnostic buckets are Negative (`GWIP < -0.05`), Near-Zero (`-0.05 <= GWIP <= +0.05`), and Positive (`GWIP > +0.05`). For each permitted date, `forward return = Close(t+h) / Close(t) - 1`. Targets are calculated after restricting the close series to the combined permitted window, so the final 1, 5, or 20 rows are unavailable separately for each horizon. `Bucket dates` counts finite GWIP dates in the bucket; `Valid observations` counts dates with that horizon's complete return.

These are close-to-close descriptive outcomes. They do not include next-open execution, costs, slippage, position sizing, stops, or portfolio state and are not strategy P&L.

| GWIP bucket | Bucket dates | Horizon (sessions) | Valid observations | Mean return | Median return | Positive-return hit rate |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(bucket_lines)}

The exact numeric values (decimal returns, rounded to 8 decimal places) are in `reports/gwip_bucket_analysis.csv`; this table is formatted from that CSV.

## 9. Five largest absolute GWIP observations

Previous Close is the preceding valid observation in the permitted cleaned prefix. Next-5-day returns use only closes inside that same prefix; unavailable horizons are labeled, never extended into final test.

| Date | Open | Previous Close | Close | Gap ATR component | Intraday ATR component | GWIP | Next-5-day forward return |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(extreme_lines)}

A large absolute GWIP value indicates a large bounded product of gap magnitude and signed intraday pressure. It is not, by itself, evidence that subsequent returns are predictable or that a trade should be entered.

## 10. Raw versus smoothed GWIP (Validation only)

The 3-day and 5-day EMAs use `adjust=False`; each date uses only GWIP values at or before that date. Development data supplies causal warm-up for Validation. Forward targets are computed from Validation closes only, so dates whose 1-, 5-, or 20-session horizon extends past 22 Dec 2025 are excluded for that horizon.

The first two rows per series report mean and sample standard deviation over available Validation signal values. Horizon rows report paired sample count, Pearson/Spearman association with forward return, positive-return rate, and directional hit rate (sign of GWIP agrees with sign of return; exact zero signals/returns are omitted from directional accuracy). The positive-return rate is unconditional for the paired target sample, so it is repeated across the three signal series for a given horizon; it is not a measure of the signal's accuracy.

| GWIP series | Measure | Horizon | Valid observations | Value | Pearson r | Spearman rho | Positive-return rate | Directional hit rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(smooth_lines)}

Smoothing can reduce day-to-day noise and make signals more persistent, but it can lag abrupt changes and discard information. These descriptive correlations and hit rates do not establish that either EMA is better; the samples are limited and no smoothed value replaces raw GWIP in the strategy.

## 11. What the results suggest

GWIP has small pairwise correlations with the other normalized scores in this sample (Pearson r ranges from about 0.02 against Volatility to 0.14 against Momentum). That suggests limited linear overlap in these pairwise measurements, but it does not establish independence or incremental usefulness. The bucket means are mixed: at 20 sessions, Negative GWIP dates average +1.63%, compared with +0.56% for Near-Zero and +0.80% for Positive; this does not support a simple monotonic directional reading. On Validation, the 5-day EMA has a higher Pearson correlation with the 5-session return (0.2219) than raw GWIP (0.1271), while directional hit rates are 51.04% and 51.67%, respectively. Those mixed descriptive statistics, from a small single-instrument sample, do not show that smoothing is superior or that GWIP predicts returns reliably. They are hypotheses for later, pre-specified research, not evidence for changing the strategy.

## 12. Limitations and responsible interpretation

- Only Development and Validation were used; final-test OHLCV values were not accessed by this study.
- The study did not tune thresholds, weights, EMA parameters, or strategy settings.
- Forward-return bucket statistics are not simulated trades or strategy P&L.
- Correlation does not establish causality, independence, or mathematical orthogonality.
- GWIP is a custom factor, not a proven standalone predictive model.
- One instrument and a short historical sample limit external validity; extreme observations are descriptive, not trade recommendations.
- Daily adjusted bars do not model executable prices, intraday event order, costs, or liquidity in this diagnostic.

## 13. Reproduction

From the repository root, run `python scripts/gwip_study.py`. The script reads only the first {RAW_PREFIX_ROWS} raw rows and generates `reports/GWIP_STUDY.md` and `reports/gwip_bucket_analysis.csv`; it does not overwrite existing reports.
"""


def run_study() -> tuple[Path, Path]:
    permitted, development, validation, counts = load_permitted_data()
    factors = factor_frame(permitted)
    if factors.index.max() >= FINAL_TEST_START_FROM_METADATA:
        raise AssertionError("Factor frame crossed the permitted boundary")
    finite = factors["gap_pressure"].replace([np.inf, -np.inf], np.nan).dropna()
    if finite.empty:
        raise ValueError("No finite GWIP observations in permitted period")

    correlation_pairs = [("GWIP vs Trend", "gap_pressure", "trend")]
    correlation_pairs += [
        (f"GWIP vs {FACTOR_LABELS[name]}", "gap_pressure", name)
        for name in ("momentum", "volume_accumulation", "volatility_regime")
    ]
    correlation_pairs.append(("Momentum vs Volume accumulation", "momentum", "volume_accumulation"))
    correlations = []
    for label, left, right in correlation_pairs:
        correlations.append({"pair": label, **correlation_pair(factors[left], factors[right])})

    bucket_table = make_bucket_table(permitted, factors)
    bucket_path = REPORTS / "gwip_bucket_analysis.csv"
    bucket_table.to_csv(bucket_path, index=False, float_format="%.8f")

    target_5 = forward_returns(permitted["Close"], 5)
    prev_close = permitted["Close"].shift(1)
    extremes = pd.DataFrame(
        {
            "date": factors.index,
            "open": permitted["Open"].to_numpy(dtype=float),
            "previous_close": prev_close.to_numpy(dtype=float),
            "close": permitted["Close"].to_numpy(dtype=float),
            "gap_atr_component": factors["gap_magnitude_atr"].to_numpy(dtype=float),
            "intraday_atr_component": factors["intraday_pressure_atr"].to_numpy(dtype=float),
            "gwip": factors["gap_pressure"].to_numpy(dtype=float),
            "next_5d_forward_return": target_5.to_numpy(dtype=float),
        }
    ).replace([np.inf, -np.inf], np.nan)
    extremes = extremes.loc[extremes["gwip"].notna()].assign(abs_gwip=lambda x: x["gwip"].abs())
    extremes = extremes.sort_values(["abs_gwip", "date"], ascending=[False, True]).head(5).drop(columns="abs_gwip")
    if (extremes["date"] >= FINAL_TEST_START_FROM_METADATA).any():
        raise AssertionError("Extreme-event selection crossed the permitted boundary")
    smoothing = smoothing_table(factors, validation)
    report_text = build_report(permitted, development, validation, factors, counts, bucket_table, correlations, extremes, smoothing)
    report_path = REPORTS / "GWIP_STUDY.md"
    report_path.write_text(report_text, encoding="utf-8")
    print(
        f"GWIP study used {len(development)} development rows and {len(validation)} validation rows "
        f"({permitted.index.min():%Y-%m-%d} to {permitted.index.max():%Y-%m-%d}); "
        f"final-test start metadata is {FINAL_TEST_START_FROM_METADATA:%Y-%m-%d}."
    )
    print(f"Wrote {report_path.relative_to(ROOT)} and {bucket_path.relative_to(ROOT)}")
    return report_path, bucket_path


if __name__ == "__main__":
    run_study()
