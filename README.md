# QuantX — Explainable Five-Factor Trading & Risk Intelligence System

**Every signal explained. Every risk assumption visible.**

## 30-second judge quick view

| Item | QuantX |
|---|---|
| Product / market | RELIANCE.NS / NSE India |
| Data | Daily adjusted OHLCV, 24 Dec 2021–24 Dec 2026; 1,234 retained sessions |
| Current verification | 23 tests passed in the latest full run; see [verification report](reports/FINAL_VERIFICATION_SUMMARY.md) |
| Historical returns | Development +2.81% / validation +0.26% / final test -0.99% |
| Demo | **Recording pending** — add the genuine unlisted video link here |
| One-page design | [Design and limitations PDF](DESIGN_AND_LIMITATIONS.pdf) |

The latest available market data ends on **24 December 2026**. QuantX is a historical research platform, not a real-time trading system.

QuantX is a deterministic research system for daily **RELIANCE.NS** data on NSE India. It turns adjusted OHLCV into an explainable **BUY**, **SELL**, or **STAY OUT** decision, sizes hypothetical positions against predefined risk limits, and evaluates the rules with a chronological historical backtest.

QuantX is a research simulation. It has no brokerage connection and does not place trades.

## Why QuantX?

Market decisions can be difficult to review when a signal has no clear rationale or when risk limits are improvised after a position is open. QuantX makes its inputs and rules inspectable: five bounded factor scores feed explicit entry and exit conditions, position sizing uses a defined stop distance, and backtests include stated transaction-cost assumptions.

The goal is to make a decision reproducible and understandable, not to claim that it will be profitable.

## Key features

- **Five-factor decision engine** with equal default weights and factor-level readings.
- **BUY / SELL / STAY OUT** decisions with a plain-language reason.
- **Portfolio risk controls** with planned risk sizing, an ATR stop, cash and exposure caps, and a maximum-drawdown lockout.
- **Chronological backtesting** with development, validation, and final-test periods, plus a same-period buy-and-hold comparison.
- **Performance and research reports** covering costs, drawdown, factor correlations, factor ablations, and sensitivity analysis.
- **Interactive Streamlit dashboard** for latest available-data decisions, factor scores, risk, historical performance, and simulated trade records.
- **Visible assumptions and limitations**, including gap handling and the small trade sample.

### Hackathon brief

**Dumroo Hackathon 2026 — Problem 1: 5-Factor Trading Decision System** ran from **27 December 2026, 7:00 PM IST to 28 December 2026, 7:00 PM IST**. The verified judging weights are:

| Category | Points |
|---|---:|
| Decision system and factors | 25 |
| Backtest quality | 25 |
| Code quality | 20 |
| Risk management | 15 |
| Demo and explanation, including AI log | 15 |

An original factor earns no additional points; it can serve as a tiebreaker between close entries.

## How the five factors work

Each factor is bounded, then combined using the configured weights in [`quantatrade/config.py`](quantatrade/config.py). The default weight is 20% per factor. The weighted score is an arithmetic average of the five factor scores.

| Factor | Implementation | Role in the decision |
|---|---|---|
| **Trend** | EMA(20) versus EMA(50), scaled by ATR(14): `tanh((EMA20 - EMA50) / ATR14)`. | Represents the direction and separation of the two smoothed price averages. Entry also requires a positive trend score. |
| **Momentum** | 20-session rate of change: `tanh(ROC20 / 0.10)`. | Captures recent price movement with a bounded score. |
| **Volume accumulation** | 20-session OBV change divided by 20 times mean volume, then passed through `tanh`. | Adds a volume-weighted view of whether closing-price direction has accumulated buying or selling volume. |
| **Volatility regime** | ATR(14) divided by close, ranked as a causal rolling percentile over 252 sessions; score is `1 - 2 × percentile`. | Gives a more positive score to lower realized-volatility percentiles. The entry gate blocks when the percentile exceeds 90%. |
| **Gap-Weighted Intraday Pressure (GWIP)** | `tanh(abs(open - previous close) / previous ATR) × tanh((close - open) / previous ATR)`. | Combines the size of the overnight gap with signed same-session open-to-close pressure. It is a hypothesis being measured, not presumed alpha. |

Signals require all five factors to be ready. Entry requires a combined score of at least **0.25**, positive trend, and volatility percentile no greater than **0.90**. A held position exits on a combined score at or below **-0.10** or when its ATR stop is crossed. The strategy is long-only, holds at most one position, and does not pyramid. There is no hard take-profit; the configured 2% monthly figure is reporting-only.

## System architecture

```mermaid
flowchart LR
    A["Historical daily OHLCV<br/>local cache, download, or supplied CSV"] --> B["data_loader.py<br/>data_validation.py"]
    B --> C["indicators.py<br/>EMA, ROC, OBV, ATR"]
    C --> D["factors.py<br/>five bounded factor scores"]
    D --> E["evaluation.py<br/>chronological 60 / 20 / 20 split"]
    E --> F["backtester.py<br/>decision_engine.py<br/>risk_manager.py"]
    F --> G["metrics.py<br/>reporting.py"]
    G --> H["reports/<br/>Markdown and CSV outputs"]
    B --> I["app/streamlit_app.py<br/>Streamlit dashboard"]
    D --> I
    E --> I
```

`evaluation.py` runs the backtest separately for each chronological split. Inside the backtest, decisions use the previous completed session and modeled entries or score exits execute at the next open. The dashboard loads and evaluates the same historical input to show the latest available-data signal and historical simulation results.

## Risk management

- **Planned risk:** the position-size calculation budgets 0.5% of pre-entry equity at the initial stop. It includes the configured round-trip cost allowance, then caps quantity by available cash and a 95% maximum exposure.
- **Protective stop:** the initial stop is 2 × ATR(14) below the modeled entry. ATR comes from the completed signal session.
- **Gap handling:** if the next open is at or below the stop, the backtest models an exit at the open. Otherwise, a daily low through the stop is modeled at the stop price.
- **Portfolio drawdown:** reaching the 10% drawdown threshold locks new entries and schedules any open-position liquidation for the next open.
- **Costs:** the baseline assumes 5 bp commission, 5 bp slippage, and 0 bp other fees **per side**. These values are simulation assumptions, not a verified broker or statutory tariff.

The 0.5% is planned stop risk, not a guarantee on realized losses. A gap through a stop can produce a larger loss, and daily OHLC does not show intraday order, liquidity, or actual slippage. The 10% lockout was not triggered in the real historical periods; regression tests exercise that path with synthetic data.

## Historical backtesting results

The preserved run uses 1,234 cleaned sessions from **2021-12-24 through 2026-12-24**, divided chronologically into development, validation, and final test. Buy-and-hold is a cash-funded purchase at the first open and sale at the final close of each split, using the same assumed per-side costs.

The local raw CSV contains **1,236 rows**. Two zero-volume, flat-OHLC records dated **2025-03-18** and **2026-01-15** are excluded before indicators and backtesting, leaving **1,234 retained daily observations**. Each placeholder has no traded volume and zero true range; retaining it would update ATR and affect later normalized scores. No replacement prices are invented or interpolated. The preserved anomaly record is [`data/reports/RELIANCE_data_anomalies.csv`](data/reports/RELIANCE_data_anomalies.csv).

| Period | QuantX return | Buy-and-hold return | QuantX trades | QuantX max drawdown | Buy-and-hold max drawdown |
|---|---:|---:|---:|---:|---:|
| Development | **+2.81%** | +12.66% | 8 | -2.53% | -24.44% |
| Validation | **+0.26%** | +29.13% | 3 | -1.47% | -11.81% |
| Final test | **-0.99%** | -22.04% | 2 | -1.20% | -26.90% |

QuantX underperformed buy-and-hold in development and validation. In the final test, both lost money; QuantX’s smaller loss coincided with much lower market exposure. Lower drawdown alone does not establish a better strategy. With only 8, 3, and 2 trades in the respective periods, these results are too sparse for strong conclusions. They are historical results, not a forecast or guarantee of future performance.

### Comparable risk view

These statistics are recomputed from each strategy's daily equity curve over the **same dates**, with the same initial capital and the same maximum-drawdown and daily-return formulas. Average exposure is mean daily close exposure; time in market is the fraction of sessions with shares held at the close. The buy-and-hold benchmark remains invested at each session close. Sharpe and Sortino are annualized from daily returns; volatility is annualized standard deviation. They are descriptive and not reliable estimates from these short, sparse strategy histories.

| Period | Strategy | Avg. exposure | Close sessions invested | Max drawdown | Ann. volatility | Sharpe | Sortino |
|---|---|---:|---:|---:|---:|---:|---:|
| Development | QuantX | 6.64% | 38.1% | -2.53% | 2.32% | 0.42 | 0.67 |
|  | Buy-and-hold | 99.94% | 100.0% | -24.44% | 22.62% | 0.29 | 0.42 |
| Validation | QuantX | 5.63% | 42.1% | -1.47% | 1.53% | 0.18 | 0.27 |
|  | Buy-and-hold | 99.96% | 100.0% | -11.81% | 19.51% | 1.44 | 2.37 |
| Final test | QuantX | 1.40% | 10.5% | -1.20% | 0.99% | -1.03 | -1.23 |
|  | Buy-and-hold | 99.84% | 100.0% | -26.90% | 24.76% | -0.88 | -1.31 |

QuantX underperformed in the rising development and validation periods primarily because its low exposure missed much of the advance. The final-test loss was also accompanied by very low exposure; two trades cannot establish reliable downside protection. QuantX was not simply “better” because its drawdown was smaller.

### Decision anatomy: real development and validation records

The short [decision walkthrough](docs/DECISION_ANATOMY.md) replays the documented development and validation splits from the checked-in CSV and current baseline configuration. It separates after-close signal dates from next-open fills and gives actual BUY-to-EXIT and STAY OUT examples. It does not use the final-test period for examples or tuning.

## Dashboard

Run the Streamlit app to inspect:

- The latest available-data decision, combined score, and rule-based explanation.
- All five factor scores, their contributions, and a development-period correlation heatmap.
- Historical split and buy-and-hold metrics, validation factor ablation, and commission sensitivity.
- Simulated portfolio equity, drawdown, risk settings, and model-generated trade records.
- Data coverage, source path and file timestamp, cleaning counts, and the zero-volume anomaly policy.

The latest decision is calculated from the last available historical close; it is not a live quote or broker instruction. Dashboard trade records are simulated fills. No actual brokerage executions are recorded.

**Demo video:** _Link to be added when a genuine demo recording is available._

**Dashboard screenshots:** No screenshot files are currently checked into the repository. To capture genuine views, run the app with `streamlit run app\streamlit_app.py`, open the local URL, and use the tabs **Overview**, **Factor Analysis**, and **Backtest Performance** (or **Risk Dashboard**) to capture the actual interface. Save the files as `docs/screenshots/overview.png`, `docs/screenshots/factor-analysis.png`, and `docs/screenshots/backtest-risk.png`; do not substitute rendered report graphics for app screenshots.

## Tech stack

| Technology | Use |
|---|---|
| Python 3.10+ | Application and research code |
| NumPy, pandas | Numerical calculations, data handling, and metrics |
| yfinance | Optional download of adjusted daily history |
| Streamlit, Plotly | Interactive dashboard and charts |
| pytest | Automated unit, integration, and dashboard checks |

## Installation and execution

### 1. Create an environment and install dependencies

From PowerShell at the repository root:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2. Provide daily OHLCV data

The original `data/raw/RELIANCE_NS.csv` is intentionally **excluded from Git**. A fresh clone will not contain the cached market data.

To download daily adjusted data with yfinance and write the local cache:

```powershell
python -m quantatrade.cli run --download
```

Or put a CSV at `data/raw/RELIANCE_NS.csv` with these columns:

```text
Date,Open,High,Low,Close,Volume
```

Create the local directory first if needed, then copy your file there:

```powershell
New-Item -ItemType Directory -Force data\raw
```

Then run the explicit local-file command:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
```

You can use another CSV path with `--input path\to\file.csv`. The cleaner validates dates and OHLCV values, removes duplicate or invalid rows, and excludes zero-volume bars whose OHLC values are all flat. It does not invent missing prices. Downloading requires network access; for an offline run, provide the CSV yourself.

### 3. Launch the dashboard and run tests

```powershell
streamlit run app\streamlit_app.py
python -m pytest -q
```

The CLI writes Markdown and CSV results into `reports/`. The local market-data CSV is ignored by Git; do not add it when publishing the repository. The latest verified test run completed with **23 passed**.

## Project structure

```text
QuantX/
├── app/
│   └── streamlit_app.py       # Streamlit research dashboard
├── data/
│   ├── raw/                   # Local input/cache; CSV files are Git-ignored
│   └── reports/               # Preserved zero-volume anomaly report
├── docs/
│   └── IMPLEMENTATION_STATUS.md
├── quantatrade/
│   ├── config.py              # Central strategy and cost settings
│   ├── data_loader.py         # Local CSV and optional download
│   ├── data_validation.py     # OHLCV validation and cleaning
│   ├── indicators.py          # EMA, ROC, OBV, ATR, volatility rank
│   ├── factors.py             # Five factor scores and explanations
│   ├── decision_engine.py     # BUY / SELL / STAY OUT rules
│   ├── risk_manager.py        # Planned position sizing
│   ├── backtester.py          # Next-open historical simulation
│   ├── evaluation.py          # Splits, benchmark, ablation, sensitivity
│   ├── metrics.py              # Performance and risk statistics
│   ├── reporting.py            # Markdown and CSV report generation
│   └── strategy_audit.py       # Bounded development/validation audit
├── reports/                   # Backtest, audit, and performance outputs
├── tests/                     # Automated tests, including Streamlit AppTest
├── DEMO_SCRIPT.md
├── DESIGN_AND_LIMITATIONS.md
├── AI_USAGE_LOG.md
├── requirements.txt
└── README.md
```

## Reports and documentation

- [Backtest report](reports/BACKTEST_REPORT.md) — split results, costs, ablation, sensitivity, and risk notes.
- [Final performance summary](reports/FINAL_PERFORMANCE_SUMMARY.md) — strategy and buy-and-hold comparison across all three periods.
- [Independent strategy audit](reports/STRATEGY_AUDIT.md) — signal frequency, factor evidence, sensitivity, risk, and recommendation.
- [Risk audit](reports/RISK_AUDIT.md) — planned versus realized trade risk and execution assumptions.
- [Factor effectiveness data](reports/FACTOR_EFFECTIVENESS.csv) — score frequencies, correlations, forward-return associations, and leave-one-out results.
- [Signal frequency data](reports/SIGNAL_FREQUENCY.csv) — actions, blocking reasons, flat-state gate counts, and exit reasons.
- [Sensitivity analysis data](reports/SENSITIVITY_ANALYSIS.csv) — baseline and bounded alternatives on development and validation.
- [Factor correlation matrix](reports/factor_correlations.csv) and [validation ablation](reports/factor_ablation_validation.csv).
- [Final requirement compliance review](reports/FINAL_REQUIREMENT_COMPLIANCE.md) — maps verified Problem 1 requirements to repository evidence and limitations.
- [Final verification summary](reports/FINAL_VERIFICATION_SUMMARY.md) — reproducibility and data-integrity checks.
- [One-page design and limitations PDF](DESIGN_AND_LIMITATIONS.pdf) — design, factors, risk, results, omissions, and AI-use summary.
- [Decision anatomy](docs/DECISION_ANATOMY.md) — reproducible development BUY/EXIT and validation STAY OUT records.
- [Implementation status](docs/IMPLEMENTATION_STATUS.md), [design and limitations](DESIGN_AND_LIMITATIONS.md), [demo script and judge Q&A](DEMO_SCRIPT.md), and [AI usage log](AI_USAGE_LOG.md).
- [Zero-volume anomaly report](data/reports/RELIANCE_data_anomalies.csv).

## Limitations and responsible use

- The system evaluates one instrument using historical daily bars. Results may be specific to this sample and do not establish future performance.
- Adjusted OHLCV came from a third-party data source and is not exchange-certified. Adjustments and available history may change.
- Trades are simulated using next-open and daily-bar stop assumptions. There is no live data feed, brokerage integration, or actual trade execution.
- Commission and slippage are configured assumptions. Taxes, statutory charges, market impact, and actual fills are not independently verified.
- Daily OHLC cannot establish intraday event order or liquidity. Opening gaps can exceed planned stop risk.
- Trade counts are small: 8 development, 3 validation, and 2 final-test trades. Factor ablation and historical metrics should be treated as descriptive evidence, not definitive proof.
- The final-test period is reported for transparency; it should not be used to tune parameters.

QuantX is for research and demonstration. It is not investment advice, and no returns are guaranteed.

## Acknowledgements and AI usage

AI assistance supported repository review, implementation and audit work, and preparation of project documentation. The trading application itself computes deterministic Python factors and rules; it makes no LLM or Gemini calls at runtime. See the [AI usage log](AI_USAGE_LOG.md) for details and qualified suggestions.
