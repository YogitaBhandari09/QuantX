# QuantaTrade

Explainable five-factor research system for **RELIANCE.NS**, NSE India, using daily adjusted OHLCV. It is a historical simulation, not a broker or live advisory system.

## Setup (Windows / Python 3.10+)

```powershell
py -3.10 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m quantatrade.cli run --download
streamlit run app\streamlit_app.py
pytest
```

With the cached file, the reproducible PowerShell command is `python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv`. Launch the dashboard from the repository root with `streamlit run app\streamlit_app.py`.

The CLI caches source data under `data/raw/RELIANCE_NS.csv`; for offline runs place a CSV with Date, Open, High, Low, Close and Volume columns there and run `python -m quantatrade.cli run`. Set `--input path.csv` to use another file. Do not fabricate or fill market prices. `auto_adjust=True` requests yfinance's adjusted OHLC; this history is a third-party convenience feed and is not an exchange-certified dataset. The output records actual available coverage, missing rows, duplicates and limitations. For final submission, preserve the downloaded data and report its provenance/update date.

The preserved cache provenance is Yahoo Finance via yfinance 1.9.0, ticker RELIANCE.NS, daily interval, five-year period, adjusted OHLC, downloaded 2026-12-27. It has 1,236 input rows from 2021-12-24 through 2026-12-24; the cleaner excludes two flagged zero-volume flat bars and uses 1,234 sessions. The raw CSV remains unmodified; see `data/reports/RELIANCE_data_anomalies.csv`.

Instrument identity is supported by the [NSE-hosted Reliance annual report](https://nsearchives.nseindia.com/annual_reports/AR_29285_RELIANCE_2025_2026_A_11007429_28052026133947.pdf), which identifies the NSE trading symbol as RELIANCE. The [yfinance download reference](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html) documents the daily interval and adjusted-price option.

## Method

Five equal-weight factors: ATR-scaled EMA(20)-EMA(50) trend; bounded 20-session ROC momentum; bounded 20-session OBV change relative to volume; a causal 252-session ATR/close percentile volatility penalty; and a gap-weighted intraday pressure factor `tanh(|O_t-C_(t-1)|/ATR_(t-1))*tanh((C_t-O_t)/ATR_(t-1))`. Indicator scores use bounded transforms, not full-sample standardization. Decisions are computed after close and orders fill at the next open. Entry requires score >= 0.25, positive trend and volatility percentile <= 0.90; exit requires score <= -0.10 or an ATR stop. A 2x ATR initial stop is checked against daily low; if open gaps below it, fill at the open. If both stop and signal exit could occur on one bar, the stop is handled first. Single long position, no pyramiding.

All tunable strategy parameters, including factor weights, thresholds, risk fraction, ATR stop multiple, commission, slippage and other-fee allowance, live in `quantatrade/config.py`. Risk sizing budgets 0.5% current equity to entry-to-stop distance, capped by cash and 95% equity exposure. Overall drawdown cap is 10%; reaching it blocks entries and schedules liquidation at the next open. There is no hard take-profit exit. The 2% monthly figure is a reporting benchmark only; there is no per-trade profit target or R-multiple. Commission is an assumed 5 bp per side plus configured 5 bp slippage and 0 bp other fees. Validation tests 5, 10 and 20 bp commission per side plus configured slippage and other fees (10/15/25 bp all-in). These are simulation assumptions, not verified statutory charges. Signals are not executable at their calculation close.

## Data-quality policy

The two identified rows (`2025-03-18`, `2026-01-15`) have zero volume and identical Open/High/Low/Close equal to the previous close. The cleaner excludes zero-volume flat-OHLC rows before indicators and execution. If retained, each would add zero to OBV, have zero true range and reduce Wilder ATR by its 1/14 update, and produce zero GWIP because intraday pressure is zero. Exclusion prevents a no-trade placeholder from shrinking ATR and changing the following session's normalized values. The next real session is compared to the previous real session; no prices are filled or invented. The report records `rows_dropped_zero_volume_flat`, and the dashboard displays the same policy.

## 24-hour hackathon submission checklist

Judging weights reflected from the supplied brief: **Decision system and factors 25 points; Backtest quality 25; Code quality 20; Risk management 15; Demo, explanation and AI log 15** (100 total).

- [x] Choose exactly one product and market; choose five explainable factors, rationale, formulas, limitations, validation evidence and at least one original factor.
- [x] Implement BUY/SELL/STAY OUT with decision explanations, entry/exit rules, position sizing, profit/loss targets, max trade risk and max overall drawdown.
- [x] Backtest at least two years of daily prices with trading costs; use chronological development, validation and unseen final periods.
- [x] Report profit by period, win rate, largest drawdown, targets, benchmark, factor ablations, correlation and cost sensitivity.
- [x] Submit working code and setup instructions, short demonstration, one-page design/limitations document, and AI usage log.
- [x] Prepare to explain the code and make a small live code change during the finalist 15-minute call.

**Suggested 24-hour order:** hours 0–2 verify the official statement/data and freeze product/market; 2–8 build factors, rules and risk controls; 8–13 verify execution, costs, tests and splits; 13–18 generate dashboard and report from real data; 18–21 finish design, AI log and demo; 21–24 perform a clean reproduction and submission check. This is a planning sequence, not a claim about an organizer's specific checkpoint times.

The weights and checklist are transcribed from the pasted hackathon brief. The referenced original PDF was not present in the supplied attachment folder, so its wording has not been independently checked.

## Research protocol and limitations

Chronological split is 60/20/20. Parameters are fixed before evaluation; validation contains factor ablation and cost sensitivity. Final-test metrics are generated by the reproducible run but must not guide tuning; the code cannot enforce human blindness. Data uses the preserved Yahoo Finance cache unless a user-provided CSV is supplied. Adjusted OHLC values can differ from broker/exchange fills and corporate-action adjustments can be revised. Daily OHLC cannot establish intraday sequence; stop handling uses a conservative gap rule. Single-stock historical results are noisy and not evidence of future profitability.

See `DESIGN_AND_LIMITATIONS.md`, `AI_USAGE_LOG.md`, `reports/BACKTEST_REPORT.md`, and `DEMO_SCRIPT.md`.
