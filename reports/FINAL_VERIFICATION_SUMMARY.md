# Final verification summary

## What was verified

This covers Dumroo Hackathon 2026, Problem 1: a five-factor trading decision system. The brief asked for design, limitations, deliberate omissions with reasons, and an AI usage summary — all captured in `DESIGN_AND_LIMITATIONS.md` and `AI_USAGE_LOG.md`.

The one-page `DESIGN_AND_LIMITATIONS.pdf` was rendered and verified as exactly one A4 page (MediaBox 595.28 × 841.89 points).

## Test and execution verification

- Command: `python -m pytest -q`
- Result: **33 passed** (latest final submission polish run).
- `python -m compileall -q quantatrade app tests`: succeeded in the final-evaluation verification.
- `python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv`: completed; repeated identical runs produced byte-identical output for ten report artifacts.
- Direct recomputation matched the split and buy-and-hold metrics, validation ablation, cost sensitivity, factor correlations, trade/equity row counts, and monthly/yearly report values.
- Streamlit AppTest passed; standalone Streamlit startup returned HTTP 200.
- The current report documents the existing baseline results. No strategy parameters were changed in final-evaluation preparation.

## Data observations and integrity

The local raw CSV contains **1,236 rows**. The cleaner excludes two zero-volume, flat-OHLC anomaly records dated **2025-03-18** and **2026-01-15** before indicator calculation and backtesting. The retained dataset therefore contains **1,234 daily observations**. Each placeholder has no traded volume and zero true range; keeping it would update Wilder ATR and alter later normalized values. No market prices are interpolated or invented.

- Raw CSV SHA-256: `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8` — matches the established baseline.
- Anomaly report SHA-256: `D14A8FD7FE076FA66065F2DE39CBF8B39D97A72914B0991CED890E682BBDAAE4` — matches the established baseline.

## Demo assets

Five dashboard screenshots are committed under `docs/screenshots/`:
- `overview.png`
- `factor-analysis.png`
- `backtest-performance.png`
- `risk-dashboard.png`
- `historical-date-explorer.png`

The local app passed a fresh HTTP 200 startup check, but Chrome could not reach the local server in this environment. The demo video is still pending; no video file is present in the repository.

## Remaining limitations

The application has no live brokerage execution. Market history is third-party adjusted OHLCV, fees and slippage are assumptions, and daily bars do not establish intraday order or liquidity. Opening gaps can exceed planned stop risk. The strategy sample has only 8 development, 3 validation, and 2 final-test trades; results are not guarantees of future performance.
