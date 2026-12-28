# QuantX — Explainable Five-Factor Trading & Risk Intelligence

**A daily signal I can explain, with risk rules I can inspect.**

I built QuantX as a research simulation for RELIANCE.NS on NSE India. It reads adjusted daily OHLCV, calculates five factor scores, produces BUY / SELL / STAY OUT decisions, and evaluates the rules with a chronological backtest. It does not connect to a broker or place orders.

## 30-second judge quick view

| Item | QuantX |
|---|---|
| Product / market | RELIANCE.NS / NSE India |
| Data | Daily adjusted OHLCV, 24 Dec 2021–24 Dec 2026; 1,234 retained sessions |
| Latest verification | **28 tests passed** in the latest full run |
| Returns | Development +2.81%; validation +0.26%; final test -0.99% |
| GWIP study | [Development + validation empirical study](reports/GWIP_STUDY.md) |
| Demo video | Recording pending; I will add the genuine unlisted link here |
| One-page design | [Design and limitations PDF](DESIGN_AND_LIMITATIONS.pdf) |

The latest available data ends on **24 December 2026**. QuantX is not a real-time trading platform.

## Why RELIANCE.NS and this data policy

I kept the project to one NSE-listed instrument so the work stays focused on the five-factor decision and risk system. That means the results describe this symbol and this historical sample; they do not represent a diversified portfolio or the wider market.

The local CSV contains 1,236 source rows. I exclude two zero-volume, flat-OHLC placeholders dated 18 March 2025 and 15 January 2026 before indicators or backtesting. They have no traded volume and zero true range; keeping either row would change Wilder ATR and later normalized values. I do not interpolate or invent replacement prices. The preserved [anomaly report](data/reports/RELIANCE_data_anomalies.csv) records the rows and handling.

The retained history has 1,234 daily observations from 24 December 2021 through 24 December 2026. The adjusted OHLC came from Yahoo Finance and is not exchange-certified. Adjusted historical prices may differ from executable prices and can be revised.

## The five factors

All five bounded scores use equal default weights of 20%, set in [`quantatrade/config.py`](quantatrade/config.py). I use the existing implementation below; I do not treat a factor as useful just because it sounds plausible.

| Factor | What I calculate | Role in the decision |
|---|---|---|
| **Trend** | EMA 20 versus EMA 50, scaled by ATR(14): `tanh((EMA20 - EMA50) / ATR14)` | Summarizes the direction and separation of smoothed prices. A positive trend is an entry gate. |
| **Momentum** | 20-session rate of change: `tanh(ROC20 / 0.10)` | Captures recent price movement in a bounded score. |
| **Volume** | 20-session OBV change divided by 20 times mean volume, then passed through `tanh` | Adds a normalized view of volume following up or down closes. |
| **Volatility** | ATR(14)/close ranked as a causal rolling percentile over 252 sessions; score is `1 - 2 × percentile` | Describes the recent volatility regime. Entry is blocked above the 90th percentile. |
| **GWIP** | `tanh(abs(Open - Previous Close) / Previous ATR) × tanh((Close - Open) / Previous ATR)` | Combines the size of an overnight gap with that day's signed open-to-close pressure. |

The idea I encoded in **Gap-Weighted Intraday Pressure (GWIP)** is that the same overnight gap can have a different story if the session closes above or below its open. The formula multiplies the bounded gap magnitude by bounded intraday pressure; these are not additive contributions. GWIP is a custom factor I wanted to test, not proven standalone alpha. In the current sample its Pearson correlation with the other factor scores is relatively small, while Momentum and Volume correlate at about **+0.84** in the GWIP study. Low correlation does not prove independence or predictive value.

The [GWIP empirical study](reports/GWIP_STUDY.md) uses Development and Validation only. Its bucket returns are descriptive close-to-close diagnostics, not simulated trade P&L. The raw GWIP remains in the strategy; neither the study nor its smoothing comparison changed the model.

## How decisions and risk work

The decision engine requires all five factors to be ready. From flat, BUY requires a combined score of at least **+0.25**, positive trend, and a volatility percentile no greater than **0.90**. A held long exits when its combined score reaches **-0.10 or lower** or the ATR stop is crossed. QuantX is long-only, holds at most one position, and does not pyramid. There is no hard per-trade take-profit. The **2% monthly figure is a reporting benchmark only**.

Signals use the completed close. Modeled entries and score exits use the next session's open; that price is not known when the signal is generated. Position sizing plans **0.5% of equity** at an initial stop **2 × ATR(14)** from entry, including the configured round-trip cost allowance, with cash and **95% exposure** caps. At a **10% peak-to-trough drawdown** threshold, new entries are blocked and an open position is scheduled for next-open liquidation.

If the next session opens through a stop, the simulation exits at that open, so realized loss can exceed planned risk. If the open is above the stop but the daily low crosses it, the assumed exit is at the stop. Daily OHLC does not show intraday order or actual liquidity.

## Architecture

```mermaid
flowchart LR
    A["Historical adjusted daily OHLCV"] --> B["data_loader.py<br/>data_validation.py"]
    B --> C["indicators.py<br/>EMA, ROC, OBV, ATR"]
    C --> D["factors.py<br/>five bounded scores, including GWIP"]
    D --> E["decision_engine.py<br/>BUY / SELL / STAY OUT"]
    E --> F["risk_manager.py<br/>planned position size"]
    F --> G["backtester.py<br/>next-open simulation"]
    G --> H["evaluation.py<br/>chronological splits, benchmark, diagnostics"]
    H --> I["metrics.py and reporting.py"]
    I --> J["reports/ CSV and Markdown"]
    B --> K["app/streamlit_app.py<br/>Streamlit research terminal"]
    D --> K
    H --> K
```

The evaluation uses the existing chronological 60/20/20 split: Development, Validation, and final test. The GWIP study uses a bounded read of only the first 988 raw rows to construct the first 987 cleaned Development + Validation observations. The final-test boundary is 23 December 2025; the study and the Historical Date Explorer exclude dates from that holdout.

## Backtest results

These are historical returns after configured transaction costs. I keep the same-period buy-and-hold comparison visible, including the periods where QuantX trailed it.

| Period | QuantX return | Buy-and-hold return | QuantX trades | QuantX win rate | QuantX max drawdown | Buy-and-hold max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Development | **+2.81%** | +12.66% | 8 | 37.50% | -2.53% | -24.44% |
| Validation | **+0.26%** | +29.13% | 3 | 33.33% | -1.47% | -11.81% |
| Final test | **-0.99%** | -22.04% | 2 | 0.00% | -1.20% | -26.90% |

QuantX underperformed buy-and-hold during the rising Development and Validation periods. It also had much lower exposure. A smaller drawdown by itself does not make a strategy better, and the final-test sample of two trades is too small to establish reliable downside protection.

| Period | Strategy | Average exposure | Sessions with shares at close | Annualized volatility | Sharpe | Sortino |
|---|---|---:|---:|---:|---:|---:|
| Development | QuantX | 6.64% | 38.1% | 2.32% | 0.42 | 0.67 |
|  | Buy-and-hold | 99.94% | 100.0% | 22.62% | 0.29 | 0.42 |
| Validation | QuantX | 5.63% | 42.1% | 1.53% | 0.18 | 0.27 |
|  | Buy-and-hold | 99.96% | 100.0% | 19.51% | 1.44 | 2.37 |
| Final test | QuantX | 1.40% | 10.5% | 0.99% | -1.03 | -1.23 |
|  | Buy-and-hold | 99.84% | 100.0% | 24.76% | -0.88 | -1.31 |

Average exposure is the mean daily close exposure. “Sessions with shares at close” is the fraction of daily rows where the simulated position held shares at the close. The benchmark stays invested at the close on all sessions. Sharpe and Sortino use annualized daily returns and are descriptive sample statistics, not reliable forecasts.

## Decision Anatomy

These are actual Development and Validation records reproduced from the existing CSV and decision/backtest implementation. I keep signal dates separate from the later modeled fills.

- **Development BUY → EXIT:** BUY after the 8 April 2022 close, score **+0.5311**; 94 shares entered at the 11 April open at **₹1,177.59**. The initial stop was **₹1,127.25**. A score exit was signaled after the 5 May close and filled at the 6 May open at **₹1,183.11**. Gross P&L was **₹519.41**, modeled costs were **₹221.91**, and net P&L was **₹297.50**.
- **Validation STAY OUT:** the 24 December 2024 close had score **-0.3818** and trend score **-0.9451**. The actual explanation was “Trend confirmation failed”; no entry was proposed.

The [full decision walkthrough](docs/DECISION_ANATOMY.md) includes all five scores, cost breakdown, and execution-date notes. These examples do not imply consistent profitability.

## Historical Date Explorer

The Trading Decisions tab has a Historical Date Explorer whose date choices are limited to warmed-up Development and Validation factor rows. It displays the actual five normalized scores, raw GWIP and its two multiplicative components, plus the existing engine's flat-state market-rule signal and explanation. I label the portfolio action unavailable because the Explorer does not infer historical position or drawdown-lockout state. It does not use a next-session open or return.

## Dashboard and demo

The dashboard separates the latest available-data signal from historical simulated trades. I can inspect the Overview, factor scores and correlations, decision details, backtest curves, risk settings, validation research, and final-test trade records. QuantX has no live brokerage execution.

No genuine dashboard screenshots or demo video are checked into this repository yet. To capture the actual app, run it locally and save genuine screenshots at:

- `docs/screenshots/overview.png` — Overview tab, showing the latest date, decision, reason, factors, and portfolio KPIs.
- `docs/screenshots/factor-analysis.png` — Factor Analysis tab, showing all five scores and the correlation heatmap.
- `docs/screenshots/backtest-risk.png` — Backtest Performance tab, showing the equity and drawdown charts. Use Risk Dashboard if you want to capture its risk cards separately.

The [3:30–4:00 demo script](DEMO_SCRIPT.md) contains the PowerShell commands, a recording checklist, and 15 likely judge questions. **Demo video:** _I will add the genuine unlisted YouTube or Drive link after recording._

## Install and run (Windows PowerShell)

From a fresh clone, create an environment and install the repository dependencies:

```powershell
Set-Location 'D:\Projects(Major)\QuantX'
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The raw `data/raw/RELIANCE_NS.csv` is excluded from Git. To download the configured adjusted daily history into the local cache:

```powershell
python -m quantatrade.cli run --download
```

Or place a CSV with `Date,Open,High,Low,Close,Volume` columns at `data/raw/RELIANCE_NS.csv`, then run:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
streamlit run app\streamlit_app.py
python -m pytest -q
python -m compileall -q quantatrade app tests scripts
python scripts/gwip_study.py
```

Downloading requires network access. The GWIP study reads only the bounded Development + Validation raw prefix and writes its own report and CSV; it does not replace the existing backtest reports.

## Deploy on Streamlit Community Cloud

The raw dataset is intentionally excluded from Git. Community Cloud downloads the pinned release CSV on first startup when `data/raw/RELIANCE_NS.csv` is absent, and checks its SHA-256 before installing it. An existing local file takes precedence. The app never falls back to a fresh Yahoo Finance download.

1. Push the project to GitHub without `data/raw/RELIANCE_NS.csv` or `.streamlit/secrets.toml`.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), choose **Create app**, then select this repository, the branch to deploy, and `app/streamlit_app.py` as the app file.
3. Open **Advanced settings**, select Python 3.10, and paste this TOML under **Secrets**:

   ```toml
   QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
   ```

4. Save and deploy. On startup, the app verifies the downloaded file against SHA-256 `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8` before atomically placing it at `data/raw/RELIANCE_NS.csv`.

For local testing without a checked-out CSV, PowerShell can provide the same setting for the current shell:

```powershell
$env:QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
streamlit run app\streamlit_app.py
```

If the URL is missing, the network request fails, or the checksum differs, the app shows a clear startup error and does not accept the download. See Streamlit's [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [secrets instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) for the current Cloud workflow.

## Judging rubric

| Official category | Points | Where I show it |
|---|---:|---|
| Decision system and factors | 25 | Five-factor calculations, actual decisions, factor explanations, and GWIP analysis |
| Backtest quality | 25 | Chronological split, next-open fills, costs, same-period buy-and-hold, and preserved reports |
| Code quality | 20 | Small Python modules, CLI, dashboard, and automated tests |
| Risk management | 15 | Position sizing, ATR stops, gap handling, and drawdown lockout |
| Demo and explanation, including AI log | 15 | Demo script, decision walkthrough, dashboard, and [AI usage log](AI_USAGE_LOG.md) |

GWIP does not earn extra points for being original; the official brief says an original factor may act as a tiebreaker between close entries.

## What I left out, and why

- **No extra instruments, markets, F&O, shorts, leverage, or intraday trading:** I kept the experiment to one daily-bar cash equity.
- **No live brokerage connection:** this project is a historical research and demonstration tool; every backtest fill is simulated.
- **No hard take-profit:** the monthly 2% number is only a reporting benchmark, and a fixed per-trade target could cut a trend trade short without supporting evidence.
- **No LLM in the trading engine:** decisions remain deterministic Python calculations that can be inspected and reproduced.
- **No parameter change from the audit:** the available trade sample did not justify changing factor weights or thresholds.

## Limitations

There are only 8 Development, 3 Validation, and 2 final-test trades. QuantX trailed buy-and-hold in Development and Validation. Momentum and Volume overlap in this sample. Commission and slippage are assumptions, taxes and market impact are not verified, and daily bars cannot establish real intraday fills. A stop gap can exceed planned risk. Historical results are not guaranteed future performance or investment advice.

## Reports and project notes

- [GWIP empirical study](reports/GWIP_STUDY.md) and [GWIP bucket data](reports/gwip_bucket_analysis.csv)
- [Backtest report](reports/BACKTEST_REPORT.md)
- [Final performance summary](reports/FINAL_PERFORMANCE_SUMMARY.md)
- [Final requirement compliance](reports/FINAL_REQUIREMENT_COMPLIANCE.md)
- [Final verification summary](reports/FINAL_VERIFICATION_SUMMARY.md)
- [Risk audit](reports/RISK_AUDIT.md)
- [Independent strategy audit](reports/STRATEGY_AUDIT.md)
- [Factor effectiveness](reports/FACTOR_EFFECTIVENESS.csv), [signal frequency](reports/SIGNAL_FREQUENCY.csv), and [sensitivity analysis](reports/SENSITIVITY_ANALYSIS.csv)
- [Factor correlations](reports/factor_correlations.csv), [validation ablation](reports/factor_ablation_validation.csv), and [commission sensitivity](reports/cost_sensitivity_validation.csv)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md), [design and limitations](DESIGN_AND_LIMITATIONS.md), [one-page PDF](DESIGN_AND_LIMITATIONS.pdf), [decision anatomy](docs/DECISION_ANATOMY.md), and [AI usage log](AI_USAGE_LOG.md)

## Project structure

```text
QuantX/
├── app/streamlit_app.py          # Streamlit research terminal
├── data/raw/                     # Local CSV; excluded from Git
├── data/reports/                 # Preserved anomaly report
├── docs/                         # Implementation status and decision walkthrough
├── quantatrade/                  # Data, indicators, factors, decisions, risk, backtest
├── reports/                      # Preserved evaluation and new GWIP study outputs
├── scripts/gwip_study.py         # Bounded Development + Validation diagnostics
├── tests/                        # Existing checks plus synthetic GWIP study tests
├── DEMO_SCRIPT.md
├── DESIGN_AND_LIMITATIONS.md
├── DESIGN_AND_LIMITATIONS.pdf
├── AI_USAGE_LOG.md
└── README.md
```

## AI use

I used AI to review the project, help with implementation and audit work, and prepare documentation. The trading engine makes no LLM or Gemini calls. In one case an AI-suggested Plotly encoding failed in AppTest; I changed the chart to explicit field mappings. I also rejected a hard per-trade take-profit and qualified factor-performance claims. The [AI usage log](AI_USAGE_LOG.md) has the full account.
