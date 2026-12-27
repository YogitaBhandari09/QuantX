# Independent strategy audit (development + validation only)

Source: `D:\Projects(Major)\QuantX\data\raw\RELIANCE_NS.csv`. Cleaning counts for research prefix only: `{'invalid_dates': 0, 'duplicate_dates': 0, 'rows_dropped_missing': 0, 'rows_dropped_invalid_ohlc': 0, 'rows_dropped_zero_volume_flat': 1}`. A line count establishes the 80% boundary; OHLCV parsing reads only the first 988 records of 1236, then cleans to 987 development/validation observations. Tail OHLCV values are not parsed or used for factor, sensitivity, backtest, or metric calculations.

## Signal frequency and trade generation

Signal counts and flat-state gate counts are in `SIGNAL_FREQUENCY.csv`. Executed BUY/SELL/STAY OUT counts are state-aware; flat-state gate counts are counterfactual opportunity diagnostics and can overlap while a long position is already open.

In development, 8 positions closed; in validation, 3 positions closed. Exit reasons over both research periods: `{'atr_stop': 5, 'score_exit': 4, 'atr_stop_gap': 1, 'end_of_data_close': 1}`.
A daily signal cannot be labelled ‘too early’ or ‘too late’ without specifying a separate objective and counterfactual exit path. Trade duration, score exits, ATR exits and their P&L are listed in the risk/trade audit data and signal frequency export.

## Factor evidence

`FACTOR_EFFECTIVENESS.csv` reports factor score frequencies, sign alignment with BUY/SELL decisions, within-period correlations, forward close-to-close return correlations and direction hit rates at 1/5/20 sessions, plus leave-one-out return deltas. These are descriptive associations, not causal estimates.
Equal weights are a transparent baseline, not established optimal weights. Momentum/volume correlation is assessed from the development and validation slices separately; high correlation indicates overlapping exposure, not that either factor should automatically be removed.

## Controlled sensitivity

`SENSITIVITY_ANALYSIS.csv` includes the baseline beside 13 predeclared, one-change-at-a-time or narrowly targeted alternatives for entry/exit thresholds, EMA periods, ROC response scale, volatility cap, GWIP weight, and the correlated momentum/volume pair. It reports development exploration and validation screening side by side. No final-test values are read or used.
The validation sample has only one year and three baseline trades. No alternative is adopted from this grid: selecting a winner would be fragile and would encourage tuning to a small validation sample. The original configuration remains unchanged.

## Risk management audit

Trade-level planned risk is calculated at entry using entry-to-initial-stop distance plus the configured round-trip assumed costs. Largest planned fraction of pre-entry equity was 0.500%; trades exceeding 0.5% planned risk: 0. This is planned stop risk, not a cap on realized loss.
Maximum actual losing-trade loss / planned risk was 1.071x. Total modeled costs on research-period trades were ₹2,998.99; the largest trade cost reconciliation error against entry/exit notionals was ₹0.00000000. A stop crossed by an opening gap fills at the open and can exceed planned risk. A low crossing the stop without an opening gap is assumed filled at the stop; daily OHLC cannot prove intraday path/liquidity.
Configured maximum drawdown is 10%. Largest observed intraday drawdown was -1.56%; no real-data 10% breach occurred in development or validation. Synthetic regression tests exercise the lockout and next-open liquidation path.
Slippage is modeled as a per-side bps cost, not as a separate price-path fill adjustment. Other fees default to 0 bp, so taxes/statutory charges are not claimed as verified or fully modeled.

## Objectives and recommendation

Absolute return: the baseline materially trails same-period buy-and-hold in both development and validation. Capital preservation: baseline drawdown and volatility are lower, but its exposure is also low; this did not translate into comparable returns. Lower drawdown alone is not evidence of a better total strategy.
Conclusion: **available evidence is insufficient to justify a strategy modification.** Keep the original five factors and configuration as the reproducible baseline, treat risk-control behavior as useful but not proven by a 10% real-data breach, and gather more independent out-of-sample periods before selecting weights or thresholds. Do not tune against the final holdout.

## Development/validation metric comparison

| Period | Strategy return | Buy-and-hold return | Strategy CAGR | Buy-hold CAGR | Strategy vol | Buy-hold vol | Strategy Sharpe | Buy-hold Sharpe | Strategy Sortino | Buy-hold Sortino | Strategy max DD | Buy-hold max DD | Strategy exposure | Buy-hold exposure |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 2.81% | 12.66% | 0.93% | 4.06% | 2.32% | 22.62% | 0.42 | 0.29 | 0.67 | 0.42 | -2.53% | -24.44% | 6.64% | 99.94% |
| Validation | 0.26% | 29.13% | 0.26% | 29.34% | 1.53% | 19.51% | 0.18 | 1.44 | 0.27 | 2.37 | -1.47% | -11.81% | 5.63% | 99.96% |
