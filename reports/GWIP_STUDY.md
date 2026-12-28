# GWIP empirical research study

## 1. Executive summary

This study measures the distribution, factor-score relationships, descriptive forward-return buckets, extreme observations, and validation-only raw-versus-smoothed diagnostics for QuantX's custom Gap-Weighted Intraday Pressure (GWIP). It is descriptive research, not a strategy change or proof of predictive power. The strategy continues to use the existing raw GWIP implementation and settings.

The study uses only **Development and Validation** observations: **740 Development** dates (2021-12-24 to 2024-12-23) and **247 Validation** dates (2024-12-24 to 2025-12-22), **987 combined permitted observations**. The final-test period starts at **2025-12-23** and its OHLCV records were not parsed or used.

## 2. Research objective

I asked whether GWIP has a distinctive score distribution, whether it overlaps linearly with other decision factors, and whether its sign or magnitude is descriptively associated with subsequent close-to-close returns. I also compared the raw score with causal 3-day and 5-day EMAs on Validation. These checks do not select a new factor or threshold.

## 3. Data source and chronological boundaries

Source: local adjusted daily OHLCV CSV at `data/raw/RELIANCE_NS.csv`. The study read only the first **988 raw records** using `pandas.read_csv(..., nrows=988)`. Existing cleaning rules removed **1** zero-volume flat-OHLC row in that prefix and retained 987 rows. The full cleaned dataset size (**1234**) and split convention are established by existing split metadata; they were used only to calculate the existing indices: `int(1234 * 0.60) = 740`, `int(1234 * 0.80) = 987`.

| Split | Cleaned rows used | Start | End |
|---|---:|---|---|
| Development | 740 | 2021-12-24 | 2024-12-23 |
| Validation | 247 | 2024-12-24 | 2025-12-22 |
| Combined permitted window | 987 | 2021-12-24 | 2025-12-22 |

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
| Finite observations | 973 |
| Mean | -0.003897 |
| Sample standard deviation | 0.148281 |
| Median | 0.000000 |
| Minimum | -0.825191 |
| Maximum | 0.868660 |
| Sample skewness | 0.091416 |
| `abs(GWIP) < 0.05` | 50.36% |
| `abs(GWIP) > 0.25` | 7.91% |

## 7. Factor-score correlations

These are pairwise Pearson and Spearman correlations of the normalized factor scores actually produced by `factor_frame` and used by the decision engine. Missing values are dropped pairwise; each row reports its own paired sample count.

| Pair | Valid paired observations | Pearson r | Spearman rho |
|---|---:|---:|---:|
| GWIP vs Trend | 938 | 0.0527 | 0.0389 |
| GWIP vs Momentum | 967 | 0.1442 | 0.1539 |
| GWIP vs Volume accumulation | 967 | 0.1040 | 0.1294 |
| GWIP vs Volatility regime | 915 | 0.0214 | 0.0481 |
| Momentum vs Volume accumulation | 967 | 0.8372 | 0.8435 |

Correlation describes linear or rank association, not causation. Low Pearson correlation does not establish independence or orthogonality. Correlation also differs from incremental predictive usefulness: a factor can be weakly correlated with peers yet add no stable forward information, or correlate with another factor while still contributing conditional information. The validation ablation in the existing audit is a separate, small-sample test of model-level incremental usefulness.

## 8. Forward-return buckets

The fixed diagnostic buckets are Negative (`GWIP < -0.05`), Near-Zero (`-0.05 <= GWIP <= +0.05`), and Positive (`GWIP > +0.05`). For each permitted date, `forward return = Close(t+h) / Close(t) - 1`. Targets are calculated after restricting the close series to the combined permitted window, so the final 1, 5, or 20 rows are unavailable separately for each horizon. `Bucket dates` counts finite GWIP dates in the bucket; `Valid observations` counts dates with that horizon's complete return.

These are close-to-close descriptive outcomes. They do not include next-open execution, costs, slippage, position sizing, stops, or portfolio state and are not strategy P&L.

| GWIP bucket | Bucket dates | Horizon (sessions) | Valid observations | Mean return | Median return | Positive-return hit rate |
|---|---:|---:|---:|---:|---:|---:|
| Negative | 251 | 1 | 251 | 0.047015% | 0.064577% | 51.394422% |
| Near-Zero | 490 | 1 | 489 | 0.028655% | 0.027424% | 51.124744% |
| Positive | 232 | 1 | 232 | 0.062849% | 0.009455% | 50.431034% |
| Negative | 251 | 5 | 249 | 0.350306% | 0.328462% | 56.224900% |
| Near-Zero | 490 | 5 | 489 | 0.205757% | 0.429429% | 55.623722% |
| Positive | 232 | 5 | 230 | 0.032323% | -0.043128% | 49.130435% |
| Negative | 251 | 20 | 245 | 1.626614% | 1.472077% | 60.408163% |
| Near-Zero | 490 | 20 | 482 | 0.557009% | 0.217712% | 51.452282% |
| Positive | 232 | 20 | 226 | 0.796516% | 0.139261% | 50.884956% |

The exact numeric values (decimal returns, rounded to 8 decimal places) are in `reports/gwip_bucket_analysis.csv`; this table is formatted from that CSV.

## 9. Five largest absolute GWIP observations

Previous Close is the preceding valid observation in the permitted cleaned prefix. Next-5-day returns use only closes inside that same prefix; unavailable horizons are labeled, never extended into final test.

| Date | Open | Previous Close | Close | Gap ATR component | Intraday ATR component | GWIP | Next-5-day forward return |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025-04-07 | 1122.5061 | 1194.3853 | 1155.7192 | 2.918775 | +1.348677 | +0.868660 | 6.313815% |
| 2023-04-17 | 1101.8867 | 1070.3291 | 1075.7589 | 1.683960 | -1.394217 | -0.825191 | -0.399144% |
| 2023-12-04 | 1210.4035 | 1182.8854 | 1195.6810 | 2.166422 | -1.159058 | -0.799459 | 1.617628% |
| 2024-06-03 | 1465.3293 | 1413.3560 | 1492.3286 | 2.163632 | +1.123975 | +0.787863 | -2.577260% |
| 2025-10-20 | 1433.3726 | 1410.2795 | 1460.0493 | 1.288237 | +1.488149 | +0.775360 | 1.370335% |

A large absolute GWIP value indicates a large bounded product of gap magnitude and signed intraday pressure. It is not, by itself, evidence that subsequent returns are predictable or that a trade should be entered.

## 10. Raw versus smoothed GWIP (Validation only)

The 3-day and 5-day EMAs use `adjust=False`; each date uses only GWIP values at or before that date. Development data supplies causal warm-up for Validation. Forward targets are computed from Validation closes only, so dates whose 1-, 5-, or 20-session horizon extends past 22 Dec 2025 are excluded for that horizon.

The first two rows per series report mean and sample standard deviation over available Validation signal values. Horizon rows report paired sample count, Pearson/Spearman association with forward return, positive-return rate, and directional hit rate (sign of GWIP agrees with sign of return; exact zero signals/returns are omitted from directional accuracy). The positive-return rate is unconditional for the paired target sample, so it is repeated across the three signal series for a given horizon; it is not a measure of the signal's accuracy.

| GWIP series | Measure | Horizon | Valid observations | Value | Pearson r | Spearman rho | Positive-return rate | Directional hit rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Raw 1-day GWIP | Mean | — | 247 | 0.005784 | — | — | — | — |
| Raw 1-day GWIP | Sample standard deviation (ddof=1) | — | 247 | 0.150579 | — | — | — | — |
| Raw 1-day GWIP | Correlation / hit rate | 1 | 246 | — | 0.0821 | 0.0866 | 52.03% | 52.05% |
| Raw 1-day GWIP | Correlation / hit rate | 5 | 242 | — | 0.1271 | 0.0749 | 58.26% | 51.67% |
| Raw 1-day GWIP | Correlation / hit rate | 20 | 227 | — | 0.0722 | -0.0179 | 65.64% | 48.00% |
| 3-day GWIP EMA | Mean | — | 247 | 0.005361 | — | — | — | — |
| 3-day GWIP EMA | Sample standard deviation (ddof=1) | — | 247 | 0.086193 | — | — | — | — |
| 3-day GWIP EMA | Correlation / hit rate | 1 | 246 | — | 0.0975 | 0.0633 | 52.03% | 51.43% |
| 3-day GWIP EMA | Correlation / hit rate | 5 | 242 | — | 0.1980 | 0.0651 | 58.26% | 53.94% |
| 3-day GWIP EMA | Correlation / hit rate | 20 | 227 | — | 0.1529 | -0.0341 | 65.64% | 45.58% |
| 5-day GWIP EMA | Mean | — | 247 | 0.004849 | — | — | — | — |
| 5-day GWIP EMA | Sample standard deviation (ddof=1) | — | 247 | 0.066331 | — | — | — | — |
| 5-day GWIP EMA | Correlation / hit rate | 1 | 246 | — | 0.1187 | 0.0605 | 52.03% | 48.98% |
| 5-day GWIP EMA | Correlation / hit rate | 5 | 242 | — | 0.2219 | 0.0972 | 58.26% | 51.04% |
| 5-day GWIP EMA | Correlation / hit rate | 20 | 227 | — | 0.2027 | 0.0325 | 65.64% | 49.12% |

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

From the repository root, run `python scripts/gwip_study.py`. The script reads only the first 988 raw rows and generates `reports/GWIP_STUDY.md` and `reports/gwip_bucket_analysis.csv`; it does not overwrite existing reports.
