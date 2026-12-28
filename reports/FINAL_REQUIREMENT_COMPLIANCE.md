# Final requirement compliance — Dumroo Hackathon 2026, Problem 1

This maps each requirement from the Problem 1 brief to what's actually implemented in the repo. The wording is summarized by topic, not a verbatim quote.

## What the brief asked for

| Requirement | Where it's implemented | Status | Limitation |
|---|---|---|---|
| One product/market, five factors including an original one | `quantatrade/config.py`, `indicators.py`, `factors.py` | Done: RELIANCE.NS / NSE India; trend, momentum, volume, volatility regime, and GWIP at equal weights. `tests/test_system.py` checks bounded, causal factor calculations. | Momentum and Volume correlate highly here; GWIP is a hypothesis, not proven alpha. |
| Explainable BUY / SELL / STAY OUT decisions with entry/exit rules | `quantatrade/decision_engine.py`, `backtester.py` | Done: state-aware decisions with reasons; entries need a score threshold, positive trend, and permitted volatility; exits use score or ATR stop. Next-open execution is modeled. | The real next-open price isn't known at signal time. No broker orders are placed. |
| Position sizing, per-trade risk, drawdown handling | `quantatrade/risk_manager.py`, `backtester.py`, `config.py` | Done: planned risk 0.5% of equity at a 2×ATR stop, cash and 95% exposure cap; at 10% drawdown entries lock and open positions liquidate next open. | A gap past the stop can exceed planned loss. The sample never hit 10% drawdown. |
| Backtest with costs across dev / validation / final-test splits | `data_loader.py`, `data_validation.py`, `evaluation.py`, `backtester.py` | Done: 1,236 raw rows, two zero-volume anomalies excluded, 1,234 kept; chronological 60/20/20 split with commission/slippage assumptions. | Third-party adjusted OHLCV, not exchange-certified. Daily bars don't show intraday liquidity. |
| Report performance, win rate, drawdown, benchmark, factor correlation, costs | `metrics.py`, `evaluation.py`, `reporting.py`, `reports/` | Done: in `BACKTEST_REPORT.md`, `FINAL_PERFORMANCE_SUMMARY.md`, split/benchmark CSVs, factor correlation, leave-one-factor-out, cost sensitivity. | Small trade counts (8 / 3 / 2). Results are descriptive, not a forecast. |
| One-page deliverable + AI usage log | `DESIGN_AND_LIMITATIONS.md`, `DESIGN_AND_LIMITATIONS.pdf`, `AI_USAGE_LOG.md` | Done: one-page PDF (A4, MediaBox 595.28 × 841.89), design doc covers scope/factors/costs/omissions/limitations. AI log covers use, mistakes, corrections, rejections. | Doesn't remove the strategy and data limitations already stated. |
| Working code, setup, demo, tests | `README.md`, `DEMO_SCRIPT.md`, `tests/test_system.py`, `app/streamlit_app.py` | Done: documented Windows commands, demo script, Streamlit dashboard, AppTest. `pytest -q`: **33 passed**. | Needs a local CSV or yfinance download; raw data is excluded from Git. |

## Honest result note

The reported baseline underperformed buy-and-hold in development and validation. Its lower observed drawdowns coincided with low exposure and do not by themselves establish a better strategy. No performance guarantee is made, and the small trade sample does not support strong conclusions.
