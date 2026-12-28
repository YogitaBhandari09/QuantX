# QuantX — Explainable Five-Factor Trading & Risk Intelligence

**A daily signal I can explain, with risk rules I can inspect.**

I built QuantX to explore whether a small, explainable set of market factors could support systematic trading decisions. It evaluates adjusted daily data for RELIANCE.NS on NSE India, shows why its rules say BUY, SELL, or STAY OUT, and tests those rules in a historical simulation. QuantX has no brokerage connection and does not place orders.

## 30-second judge quick view

| | What I built |
|---|---|
| Instrument | RELIANCE.NS, NSE India; daily adjusted OHLCV |
| Data window | 24 Dec 2021–24 Dec 2026; 1,234 retained sessions |
| Latest test run | 33 tests passed |
| Returns | Development +2.81%; validation +0.26%; final test -0.99% |
| GWIP research | [Empirical study](reports/GWIP_STUDY.md) and [bucket data](reports/gwip_bucket_analysis.csv) |
| One-page design | [Design and limitations PDF](DESIGN_AND_LIMITATIONS.pdf) |
| Demo video | Recording pending; I will add the genuine link after recording |

The latest available-data decision is calculated after the latest completed close in the local dataset. It is not a live quote or order instruction.

## Why RELIANCE.NS and NSE India

I kept the study to one NSE-listed company so I could focus on the decision rules, risk handling, and backtest. The results describe this instrument and this sample. They do not describe a diversified portfolio or the wider Indian market.

The local CSV has 1,236 source rows. The data cleaner excludes two zero-volume, flat-OHLC placeholders dated 18 Mar 2025 and 15 Jan 2026 before calculating indicators or backtesting. I do not fill those rows or invent prices. The [anomaly report](data/reports/RELIANCE_data_anomalies.csv) records the observations and handling. The retained dataset has 1,234 daily sessions from 24 Dec 2021 through 24 Dec 2026.

The original adjusted daily OHLCV came from Yahoo Finance. It is third-party data, not exchange-certified, and adjusted historical prices may differ from executable prices or be revised. The local raw CSV is excluded from Git. Its published release has SHA-256 `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8`.

## The five factors

I chose factors that describe different parts of daily price and volume behavior. Each factor is normalized to a bounded score and has an equal default weight of 20%, as set in [`quantatrade/config.py`](quantatrade/config.py).

| Factor | What QuantX calculates | Why I included it |
|---|---|---|
| **Trend** | EMA 20 versus EMA 50, scaled by ATR(14): `tanh((EMA20 − EMA50) / ATR14)` | Summarizes the direction and separation of smoothed prices. Positive trend is an entry gate. |
| **Momentum** | 20-session rate of change: `tanh(ROC20 / 0.10)` | Captures the recent direction and size of price movement. |
| **Volume** | 20-session OBV change divided by 20 times mean volume, then passed through `tanh` | Adds a bounded view of volume following up and down closes. |
| **Volatility** | ATR(14)/close ranked as a causal 252-session rolling percentile; score is `1 − 2 × percentile` | Describes the volatility regime. Entry is blocked above the 90th percentile. |
| **GWIP** | `tanh(abs(Open − Previous Close) / Previous ATR) × tanh((Close − Open) / Previous ATR)` | Combines the size of an overnight gap with that session’s signed open-to-close pressure. |

### Why I added GWIP

I wanted to represent that an overnight gap can be followed by buying or selling pressure during the session. Gap-Weighted Intraday Pressure (GWIP) multiplies the bounded gap-magnitude term by the bounded, signed intraday-pressure term. The components are not additive contributions.

GWIP is a custom factor I wanted to test, not proven standalone alpha. The [GWIP study](reports/GWIP_STUDY.md) uses Development and Validation only. It finds small pairwise Pearson correlations between GWIP and the other factor scores in this sample, while Momentum and Volume overlap strongly (Pearson about +0.84). Correlation does not establish independence, causality, or predictive value. The study’s close-to-close bucket returns are diagnostics, not strategy P&L. Neither the study nor its EMA comparison changed the strategy.

## How decisions and risk work

The decision engine waits until all five factors are ready. From a flat state, BUY requires a combined score of at least **+0.25**, positive Trend, and a Volatility percentile at or below **0.90**. While holding a long, the engine exits when the combined score is **−0.10 or lower** or the ATR stop is crossed. QuantX is long-only, holds at most one position, and does not pyramid.

Signals use a completed close. Modeled entries and score exits execute at the next session’s open, which is unknown when the signal is created. Initial sizing plans risk of **0.5% of equity** at a stop **2 × ATR(14)** from entry, including configured round-trip costs, subject to available cash and a **95% exposure cap**. At the **10% peak-to-trough drawdown** threshold, new entries are blocked and an open position is scheduled for next-open liquidation.

There is no hard per-trade take-profit. The **2% monthly figure is a reporting benchmark only**. If the next session opens through a stop, the simulation exits at that open and realized loss can exceed planned risk. If the open is above the stop but the daily low crosses it, the assumed exit is at the stop. Daily OHLC does not reveal intraday order or actual liquidity.

## Architecture

```mermaid
flowchart LR
    A["Adjusted daily OHLCV"] --> B["Data loading and validation"]
    B --> C["Indicators: EMA, ROC, OBV, ATR"]
    C --> D["Five normalized factors, including GWIP"]
    D --> E["Decision engine: BUY / SELL / STAY OUT"]
    E --> F["Position sizing and risk rules"]
    F --> G["Next-open historical simulation"]
    G --> H["Chronological evaluation and benchmark"]
    H --> I["Metrics and reports"]
    B --> J["Streamlit dashboard"]
    D --> J
    H --> J
```

The existing chronological split is 60/20/20: Development, Validation, and final test. The GWIP study reads only the first 988 raw rows to form the first 987 cleaned Development + Validation rows. The final-test period starts on 23 Dec 2025. The study and Historical Date Explorer exclude that holdout.

## Historical performance

These returns include the configured transaction costs. The table keeps the same-period buy-and-hold comparison visible, including the periods where QuantX trailed it.

| Period | QuantX return | Buy-and-hold return | QuantX trades | Win rate | QuantX max drawdown | Buy-and-hold max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Development | **+2.81%** | +12.66% | 8 | 37.50% | -2.53% | -24.44% |
| Validation | **+0.26%** | +29.13% | 3 | 33.33% | -1.47% | -11.81% |
| Final test | **-0.99%** | -22.04% | 2 | 0.00% | -1.20% | -26.90% |

QuantX trailed buy-and-hold during the rising Development and Validation periods and had much lower exposure. A smaller drawdown alone does not make a strategy better. The final-test sample contains only two trades, so it cannot establish reliable downside protection.

| Period | Strategy | Average exposure | Sessions with shares at close | Annualized volatility | Sharpe | Sortino |
|---|---|---:|---:|---:|---:|---:|
| Development | QuantX | 6.64% | 38.1% | 2.32% | 0.42 | 0.67 |
|  | Buy-and-hold | 99.94% | 100.0% | 22.62% | 0.29 | 0.42 |
| Validation | QuantX | 5.63% | 42.1% | 1.53% | 0.18 | 0.27 |
|  | Buy-and-hold | 99.96% | 100.0% | 19.51% | 1.44 | 2.37 |
| Final test | QuantX | 1.40% | 10.5% | 0.99% | -1.03 | -1.23 |
|  | Buy-and-hold | 99.84% | 100.0% | 24.76% | -0.88 | -1.31 |

Exposure is mean daily close exposure. “Sessions with shares at close” is the share of rows where the simulated strategy held shares at the close. The benchmark stayed invested at every close. Sharpe and Sortino use annualized daily returns; these sample statistics are not forecasts. Historical results do not guarantee future performance.

## Two decisions from the record

These are actual Development and Validation records from the existing decision and backtest outputs. I keep each signal date separate from its later modeled fill.

- **Development BUY → EXIT:** after the 8 Apr 2022 close, the BUY score was **+0.5311**. The simulation entered 94 shares at the 11 Apr open for **₹1,177.59** with an initial stop at **₹1,127.25**. The score exit was signaled after the 5 May close and filled at the 6 May open for **₹1,183.11**. Gross P&L was **₹519.41**, modeled costs were **₹221.91**, and net P&L was **₹297.50**.
- **Validation STAY OUT:** the 24 Dec 2024 close had a score of **−0.3818** and Trend score of **−0.9451**. The engine explanation was “Trend confirmation failed,” so it proposed no entry.

The [Decision Anatomy walkthrough](docs/DECISION_ANATOMY.md) has the five scores, cost breakdown, and execution-date notes. These examples do not imply consistent profitability.

## Historical Date Explorer

The Trading Decisions tab includes a Historical Date Explorer limited to warmed-up Development and Validation rows. It displays the selected date’s actual five normalized scores, raw GWIP, its two multiplicative components, and the existing engine’s flat-state market-rule signal and explanation. The Explorer labels portfolio action unavailable because it does not reconstruct historical position or drawdown-lockout state. It does not use a next-session open or subsequent return.

## Dashboard

**[Open the live QuantX app on Streamlit Community Cloud](https://quantx-research.streamlit.app/)**

I use the dashboard to inspect the latest available-data decision, its factor breakdown, the historical simulation, and the risk rules. These screenshots show the current application; the charts and trade records are historical simulations, not live brokerage activity.

### Overview and latest decision

![Overview and latest trading decision](docs/screenshots/overview.png)

*The Overview brings the latest available-data signal and the historical backtest summary together.*

### Five factors and correlation

![Five factors, GWIP and correlation heatmap](docs/screenshots/factor-analysis.png)

*The Factor Analysis tab shows the five factor scores, GWIP, and their correlation heatmap.*

### Backtest performance

![Historical equity and drawdown analysis](docs/screenshots/backtest-performance.png)

*The Backtest Performance tab shows simulated historical equity and drawdown.*

### Risk dashboard

![Portfolio risk controls](docs/screenshots/risk-dashboard.png)

*The Risk Dashboard shows the configured risk controls and historical portfolio risk measures.*

### Historical Date Explorer

![Historical decision explanations and GWIP decomposition](docs/screenshots/historical-date-explorer.png)

*The Explorer explains a selected Development or Validation signal and shows GWIP's multiplicative components.*

The [demo script](DEMO_SCRIPT.md) has presentation steps and 15 likely judge questions. **Demo video:** recording pending; I will add the genuine unlisted link after recording.

## Install and run (Windows PowerShell)

From the repository root, create a Python 3.10 environment and install the pinned project dependency ranges:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The raw file is excluded from Git. To reproduce the published dataset, download the CSV from the [QuantX data release](https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv) and put it at `data/raw/RELIANCE_NS.csv`. Then run:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
streamlit run app\streamlit_app.py
python -m pytest -q
python -m compileall -q quantatrade app tests scripts
python scripts/gwip_study.py
```

`python -m quantatrade.cli run --download` is also available as an explicit request to fetch current adjusted data with yfinance. It does not reproduce the pinned release history. The Streamlit app does not use that command or silently fetch newer Yahoo Finance data.

## Deploy on Streamlit Community Cloud

The app prefers `data/raw/RELIANCE_NS.csv`. If that file is absent, it downloads the release CSV from `QUANTX_DATA_URL`, verifies SHA-256 `3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8`, then installs it atomically. It will not accept a hash mismatch.

1. Push the repository to GitHub without the raw CSV or `.streamlit/secrets.toml`.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from this repository and select the branch to deploy and `app/streamlit_app.py` as the app file.
3. In **Advanced settings**, choose Python 3.10 and paste this under **Secrets**:

   ```toml
   QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
   ```

4. Save the settings and deploy. If the URL is missing, the download fails, or its hash differs, the app displays an error instead of accepting the file.

For local testing without the CSV, PowerShell can set the same variable for the current shell:

```powershell
$env:QUANTX_DATA_URL = "https://github.com/YogitaBhandari09/QuantX/releases/download/quantx-data-v1/RELIANCE_NS.csv"
streamlit run app\streamlit_app.py
```

See Streamlit’s [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [secrets guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

## Hackathon judging alignment

| Official category | Points | Evidence in QuantX |
|---|---:|---|
| Decision system and factors | 25 | Five factors, decision explanations, and GWIP research |
| Backtest quality | 25 | Chronological splits, next-open fills, costs, and same-period benchmark |
| Code quality | 20 | Modular Python code, CLI, dashboard, and tests |
| Risk management | 15 | Position sizing, ATR stops, gap handling, and drawdown lockout |
| Demo and explanation, including AI log | 15 | Dashboard, demo script, decision walkthrough, and [AI usage log](AI_USAGE_LOG.md) |

The project does not claim that an original factor is automatically useful. GWIP’s originality may act as a tiebreaker between close entries under the official brief; its performance still needs evidence.

## What I deliberately left out

- **More instruments, markets, F&O, shorts, leverage, and intraday trading:** I kept this study to one daily-bar cash equity.
- **Live brokerage execution:** every entry and exit shown here is simulated.
- **A hard take-profit:** the 2% monthly value is a reporting benchmark. I did not add a per-trade target without evidence that it would preserve trend trades.
- **An LLM in the trading engine:** signals are deterministic Python calculations.
- **A strategy parameter change after the audit:** the available sample did not justify changing factor weights or thresholds.

## Limitations

QuantX trailed buy-and-hold in Development and Validation and made only two trades in the final test. Momentum and Volume overlap in this sample. Commission and slippage are assumptions; taxes, market impact, liquidity, and actual intraday execution are not verified. A stop gap can exceed planned risk. These historical simulations are not investment advice or a promise of future returns.

## Reports and project notes

- [GWIP empirical study](reports/GWIP_STUDY.md) and [GWIP bucket data](reports/gwip_bucket_analysis.csv)
- [Backtest report](reports/BACKTEST_REPORT.md), [final performance summary](reports/FINAL_PERFORMANCE_SUMMARY.md), and [risk audit](reports/RISK_AUDIT.md)
- [Final requirement compliance](reports/FINAL_REQUIREMENT_COMPLIANCE.md) and [final verification summary](reports/FINAL_VERIFICATION_SUMMARY.md)
- [Independent strategy audit](reports/STRATEGY_AUDIT.md), [factor effectiveness](reports/FACTOR_EFFECTIVENESS.csv), [signal frequency](reports/SIGNAL_FREQUENCY.csv), and [sensitivity analysis](reports/SENSITIVITY_ANALYSIS.csv)
- [Factor correlations](reports/factor_correlations.csv), [validation ablation](reports/factor_ablation_validation.csv), and [commission sensitivity](reports/cost_sensitivity_validation.csv)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md), [design and limitations](DESIGN_AND_LIMITATIONS.md), [one-page design PDF](DESIGN_AND_LIMITATIONS.pdf), [Decision Anatomy](docs/DECISION_ANATOMY.md), and [AI usage log](AI_USAGE_LOG.md)

## Project structure

```text
QuantX/
├── app/streamlit_app.py          # Streamlit research terminal
├── data/raw/                     # Local CSV; excluded from Git
├── data/reports/                 # Preserved anomaly report
├── docs/                         # Implementation status and decision walkthrough
├── quantatrade/                  # Data, indicators, factors, decisions, risk, backtest
├── reports/                      # Audits, evaluation output, and GWIP research
├── scripts/gwip_study.py         # Bounded Development + Validation diagnostics
├── tests/                        # System and synthetic GWIP tests
├── DEMO_SCRIPT.md
├── DESIGN_AND_LIMITATIONS.md
├── DESIGN_AND_LIMITATIONS.pdf
├── AI_USAGE_LOG.md
└── README.md
```

## AI use

I used AI to help review the brief, inspect and implement parts of the project, and prepare audit and demo documentation. No LLM or Gemini call runs in the trading engine. The [AI usage log](AI_USAGE_LOG.md) records the work, rejected suggestions, and verification.
