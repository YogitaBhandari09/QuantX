# QuantX

**An Explainable Five-Factor Trading Decision System**

I built QuantX to explore whether five explainable market factors could support systematic trading decisions. It analyses adjusted daily data for RELIANCE.NS on NSE India, explains BUY, SELL, and STAY OUT signals, and evaluates the rules in a historical simulation. It is a research project, not a live trading service; it does not connect to a broker or place orders.

**[Open QuantX on Streamlit Community Cloud](https://quantx-research.streamlit.app/)**

```mermaid
flowchart LR
    A["Daily OHLCV data"] --> B["Five explainable factors"]
    B --> C["BUY / SELL / STAY OUT decision"]
    C --> D["Risk controls & position sizing"]
    D --> E["Historical backtest"]
    E --> F["Streamlit dashboard"]
```

## Dashboard preview

The dashboard separates the latest available-data signal from historical backtest results. The charts and trade records below are simulations, not live brokerage activity.

### Overview and latest decision

![Overview and latest trading decision](docs/screenshots/overview.png)

*The Overview shows the latest available-data decision and historical performance summary.*

### Five factors and correlation

![Five factors, GWIP and correlation heatmap](docs/screenshots/factor-analysis.png)

*The Factor Analysis tab shows all five scores, GWIP, and their correlation heatmap.*

### Backtest performance

![Historical equity and drawdown analysis](docs/screenshots/backtest-performance.png)

*The Backtest Performance tab shows historical simulated equity and drawdown.*

### Risk dashboard

![Portfolio risk controls](docs/screenshots/risk-dashboard.png)

*The Risk Dashboard shows portfolio risk measures and configured controls.*

### Historical Date Explorer

![Historical decision explanations and GWIP decomposition](docs/screenshots/historical-date-explorer.png)

*The Explorer shows a selected historical signal, its explanation, and GWIP's multiplicative components.*

## Features

- Five-factor decision engine with equal default weights.
- BUY, SELL, and STAY OUT decisions with rule explanations.
- Position sizing, ATR stops, exposure limits, and drawdown lockout.
- Chronological historical backtesting with transaction-cost assumptions and a same-period buy-and-hold comparison.
- Streamlit dashboard for decisions, factor analysis, performance, risk, and trade history.
- GWIP distribution, correlation, forward-return bucket, and smoothing research.
- Historical Date Explorer for warmed-up Development and Validation dates.
- Pinned dataset bootstrap for Streamlit Community Cloud, with SHA-256 verification.

## Data and instrument

QuantX uses RELIANCE.NS daily adjusted OHLCV data for NSE India. The retained history covers **24 Dec 2021 through 24 Dec 2026** and contains **1,234 sessions**. The local CSV has 1,236 source rows; the data cleaner excludes the two zero-volume, flat-OHLC placeholders dated 18 Mar 2025 and 15 Jan 2026 before indicators or backtesting. I do not fill those rows or invent replacement prices. The preserved [anomaly report](data/reports/RELIANCE_data_anomalies.csv) records the rows and handling.

The original adjusted data came from Yahoo Finance. It is third-party data, not exchange-certified; adjusted historical prices can differ from executable prices and may be revised. The raw CSV is excluded from Git. The published snapshot is available from the [QuantX data release](https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv) and has SHA-256 `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8`.

## Five-factor methodology

I chose factors that describe different parts of daily price and volume behavior. Each factor is normalized to a bounded score and has a default weight of 20%, as configured in [`quantatrade/config.py`](quantatrade/config.py).

| Factor | Calculation | Role |
|---|---|---|
| **Trend** | EMA 20 versus EMA 50, scaled by ATR(14): `tanh((EMA20 − EMA50) / ATR14)` | Summarizes direction and separation of smoothed prices. Positive Trend is an entry gate. |
| **Momentum** | 20-session ROC: `tanh(ROC20 / 0.10)` | Captures the recent direction and size of price movement. |
| **Volume** | 20-session OBV change divided by 20 times mean volume, then passed through `tanh` | Adds a bounded measure of volume following up and down closes. |
| **Volatility** | ATR(14)/close ranked as a causal 252-session rolling percentile; score is `1 − 2 × percentile` | Describes the volatility regime. Entry is blocked above the 90th percentile. |
| **GWIP** | `tanh(abs(Open − Previous Close) / Previous ATR) × tanh((Close − Open) / Previous ATR)` | Combines overnight gap magnitude with that session's signed open-to-close pressure. |

### Why I added GWIP

I wanted to test whether the relationship between an overnight gap and the same session's open-to-close pressure could add a useful daily signal. Gap-Weighted Intraday Pressure (GWIP) multiplies the bounded gap-magnitude term by the bounded, signed intraday-pressure term. Its components are not additive contributions.

GWIP is a custom factor, not a proven standalone predictor. The [GWIP empirical study](reports/GWIP_STUDY.md) uses Development and Validation data only. It reports 973 finite GWIP values, a mean of −0.003897, and sample standard deviation of 0.148281. GWIP's pairwise Pearson correlations with the other scores range from about 0.02 with Volatility to 0.14 with Momentum. Momentum and Volume overlap more strongly, with Pearson correlation 0.8372.

The fixed GWIP buckets do not show a simple monotonic relationship with forward returns: the 20-session mean was +1.626614% for Negative, +0.557009% for Near-Zero, and +0.796516% for Positive GWIP dates. On Validation, the 5-day GWIP EMA had a 5-session forward-return Pearson correlation of 0.2219 versus 0.1271 for raw GWIP; directional hit rates were 51.04% and 51.67%, respectively. These are small-sample descriptive findings, not proof that GWIP or smoothing predicts returns. The full methods and tables are in the [GWIP report](reports/GWIP_STUDY.md) and [bucket CSV](reports/gwip_bucket_analysis.csv).

## Decisions and risk management

The decision engine waits until all five factors are ready. From a flat state, BUY requires a combined score of at least **+0.25**, positive Trend, and a Volatility percentile at or below **0.90**. While holding a long, the engine exits when the combined score is **−0.10 or lower** or the ATR stop is crossed. QuantX is long-only, holds at most one position, and does not pyramid.

Signals use a completed close. Modeled entries and score exits execute at the next session's open, which is unknown when the signal is generated. Initial position sizing plans risk of **0.5% of equity** at a stop **2 × ATR(14)** from entry, including configured round-trip costs, subject to available cash and a **95% exposure cap**. At the **10% peak-to-trough drawdown** threshold, new entries are blocked and an open position is scheduled for next-open liquidation.

These are risk rules and planned values, not guarantees of realized loss. If the next session opens through a stop, the simulation exits at that open, so realized loss can exceed planned risk. If the open is above the stop but the daily low crosses it, the assumed exit is at the stop. Daily OHLC does not reveal intraday order or actual liquidity.

There is no hard per-trade take-profit. The **2% monthly value is a reporting benchmark only** and does not drive entries or exits.

## Architecture

```mermaid
flowchart LR
    A["Adjusted daily OHLCV"] --> B["Data loading and validation"]
    B --> C["Indicators: EMA, ROC, OBV, ATR"]
    C --> D["Five normalized factors, including GWIP"]
    D --> E["Decision engine: BUY / SELL / STAY OUT"]
    E --> F["Risk manager and position sizing"]
    F --> G["Next-open historical simulation"]
    G --> H["Chronological evaluation and benchmark"]
    H --> I["Metrics and reports"]
    B --> J["Streamlit dashboard"]
    D --> J
    H --> J
```

The existing chronological split is 60/20/20: Development, Validation, and final test. For GWIP research and the Historical Date Explorer, the script reads only the first 988 raw rows to form the first 987 cleaned Development + Validation rows. The final-test period starts on 23 Dec 2025; both features exclude it.

## Backtesting and results

These historical returns include configured transaction costs. QuantX trailed buy-and-hold in Development and Validation. The final-test period had only two QuantX trades, so it is too small to establish reliable performance or downside protection.

| Period | QuantX return | Buy-and-hold return | QuantX trades | Win rate | QuantX max drawdown | Buy-and-hold max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Development | **+2.81%** | +12.66% | 8 | 37.50% | -2.53% | -24.44% |
| Validation | **+0.26%** | +29.13% | 3 | 33.33% | -1.47% | -11.81% |
| Final test | **-0.99%** | -22.04% | 2 | 0.00% | -1.20% | -26.90% |

| Period | Strategy | Average exposure | Sessions with shares at close | Annualized volatility | Sharpe | Sortino |
|---|---|---:|---:|---:|---:|---:|
| Development | QuantX | 6.64% | 38.1% | 2.32% | 0.42 | 0.67 |
|  | Buy-and-hold | 99.94% | 100.0% | 22.62% | 0.29 | 0.42 |
| Validation | QuantX | 5.63% | 42.1% | 1.53% | 0.18 | 0.27 |
|  | Buy-and-hold | 99.96% | 100.0% | 19.51% | 1.44 | 2.37 |
| Final test | QuantX | 1.40% | 10.5% | 0.99% | -1.03 | -1.23 |
|  | Buy-and-hold | 99.84% | 100.0% | 24.76% | -0.88 | -1.31 |

Exposure is mean daily close exposure. “Sessions with shares at close” is the fraction of rows where the simulated strategy held shares at the close; the benchmark stayed invested at every close. Sharpe and Sortino use annualized daily returns and are descriptive sample statistics, not forecasts. Lower drawdown alone does not make the strategy better. These are historical simulated results, not predictions of future returns.

## Decision examples

These are actual Development and Validation records from the existing decision and backtest outputs. Signal dates are distinct from the later modeled fills.

- **Development BUY → EXIT:** after the 8 Apr 2022 close, the BUY score was **+0.5311**. The simulation entered 94 shares at the 11 Apr open for **₹1,177.59** with an initial stop at **₹1,127.25**. The score exit was signaled after the 5 May close and filled at the 6 May open for **₹1,183.11**. Gross P&L was **₹519.41**, modeled costs were **₹221.91**, and net P&L was **₹297.50**.
- **Validation STAY OUT:** the 24 Dec 2024 close had a score of **−0.3818** and Trend score of **−0.9451**. The engine explanation was “Trend confirmation failed,” so it proposed no entry.

The [Decision Anatomy walkthrough](docs/DECISION_ANATOMY.md) includes the five scores, cost breakdown, and execution-date notes. These examples do not imply consistent profitability.

## Historical Date Explorer

The Trading Decisions tab includes an Explorer limited to warmed-up Development and Validation dates. It displays the selected date's five normalized scores, raw GWIP, both GWIP components, and the existing engine's flat-state market-rule signal and explanation. Portfolio action is labeled unavailable because the Explorer does not reconstruct historical position or drawdown-lockout state. It does not use a next-session open or subsequent return.

## Technology and repository layout

The project uses Python, pandas, NumPy, yfinance for the explicit CLI download option, Streamlit, Plotly, and pytest. There are no LLM dependencies in the trading engine.

```text
QuantX/
├── app/streamlit_app.py          # Streamlit research terminal
├── data/raw/                     # Local CSV; excluded from Git
├── data/reports/                 # Preserved anomaly report
├── docs/                         # Implementation status and decision walkthrough
├── docs/screenshots/             # Dashboard screenshots embedded above
├── quantatrade/                  # Data, indicators, factors, decisions, risk, backtest
├── reports/                      # Audits, evaluation output, and GWIP research
├── scripts/gwip_study.py         # Bounded Development + Validation diagnostics
├── tests/                        # System, data-bootstrap, and GWIP tests
├── DEMO_SCRIPT.md
├── DESIGN_AND_LIMITATIONS.md
├── DESIGN_AND_LIMITATIONS.pdf
├── AI_USAGE_LOG.md
└── README.md
```

## Install and run locally

In PowerShell, clone the repository, create a Python 3.10 environment, and install the project requirements:

```powershell
git clone https://github.com/YogitaBhandari09/QuantX.git
Set-Location QuantX
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The raw dataset is excluded from Git. Download the [pinned CSV release](https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv) and place it at `data/raw/RELIANCE_NS.csv` to use the published historical snapshot. Then run:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
streamlit run app\streamlit_app.py
python -m pytest -q
python -m compileall -q quantatrade app tests scripts
python scripts/gwip_study.py
```

`python -m quantatrade.cli run --download` is an explicit option to fetch current adjusted data with yfinance. It does not reproduce the pinned release snapshot. The Streamlit app does not silently fetch newer Yahoo Finance data.

## Streamlit Community Cloud

The app first uses `data/raw/RELIANCE_NS.csv` when it exists. Otherwise, it downloads from `QUANTX_DATA_URL`, verifies SHA-256 `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8`, then installs the file atomically. A missing URL, network error, or hash mismatch is shown as a startup error; the app does not accept an unverified file.

1. Push the repository to GitHub without the raw CSV or `.streamlit/secrets.toml`.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from this repository and select the branch and `app/streamlit_app.py` entrypoint.
3. In **Advanced settings**, choose Python 3.10 and enter this under **Secrets**:

   ```toml
   QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
   ```

4. Save and deploy. The live app is [quantx-research.streamlit.app](https://quantx-research.streamlit.app/).

For local startup without the CSV, PowerShell can set the same value for the current shell:

```powershell
$env:QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
streamlit run app\streamlit_app.py
```

See Streamlit's [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [secrets guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

## Project documentation

- [Backtest report](reports/BACKTEST_REPORT.md)
- [Final performance summary](reports/FINAL_PERFORMANCE_SUMMARY.md)
- [Final requirement compliance](reports/FINAL_REQUIREMENT_COMPLIANCE.md)
- [Final verification summary](reports/FINAL_VERIFICATION_SUMMARY.md)
- [Risk audit](reports/RISK_AUDIT.md)
- [Independent strategy audit](reports/STRATEGY_AUDIT.md)
- [Factor effectiveness](reports/FACTOR_EFFECTIVENESS.csv), [sensitivity analysis](reports/SENSITIVITY_ANALYSIS.csv), and [signal frequency](reports/SIGNAL_FREQUENCY.csv)
- [GWIP empirical study](reports/GWIP_STUDY.md) and [GWIP bucket analysis](reports/gwip_bucket_analysis.csv)
- [Design and limitations](DESIGN_AND_LIMITATIONS.md) and [one-page design PDF](DESIGN_AND_LIMITATIONS.pdf)
- [AI usage log](AI_USAGE_LOG.md), [demo script](DEMO_SCRIPT.md), and [Decision Anatomy](docs/DECISION_ANATOMY.md)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md)

## Limitations and scope

QuantX covers one instrument and one market using historical daily data. It has no live brokerage execution and does not promise returns. It underperformed buy-and-hold in Development and Validation and produced only two final-test trades. That sample is too small to support a reliable claim about downside protection. Momentum and Volume overlap in this sample. Transaction costs are assumptions; taxes, market impact, liquidity, and real intraday execution are not verified. A stop gap can exceed planned risk.

I left out additional stocks, F&O, and intraday trading to keep the experiment focused on one daily-bar strategy. I also left out LLM-based trading decisions; the engine uses deterministic Python rules that can be inspected and reproduced.
