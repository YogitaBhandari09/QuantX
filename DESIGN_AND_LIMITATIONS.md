# QuantX - Explainable Five-Factor Trading Decision System

Built for Dumroo Hackathon 2026, Problem 1: a five-factor trading decision system.

I built QuantX to explore whether five explainable market factors could support systematic trading decisions. It evaluates RELIANCE.NS on NSE India using adjusted daily OHLCV, explains BUY, SELL, and STAY OUT signals, and tests the rules as a historical simulation. It does not connect to a broker or place orders.

```mermaid
flowchart LR
    A["Adjusted daily OHLCV (RELIANCE.NS)"] --> B["Indicators: EMA, ROC, OBV, ATR"]
    B --> C["Five normalized factors (equal 20% weights)"]
    C --> D["Combined score → BUY / SELL / STAY OUT"]
    D --> E["Risk manager: size, ATR stop, drawdown lockout"]
    E --> F["Next-open historical backtest"]
    F --> G["Metrics, reports, and Streamlit dashboard"]
```

## Design

The data came from Yahoo Finance through yfinance and covers 24 Dec 2021 to 24 Dec 2026. The source CSV has 1,236 rows. Two zero-volume, flat-OHLC placeholders (18 Mar 2025 and 15 Jan 2026) are excluded before indicators and execution, leaving 1,234 observations. I do not fill or invent prices. The dataset is third-party adjusted data, not exchange-certified.

| Factor | Why I use it |
|---|---|
| Trend | EMA 20 vs EMA 50, scaled by ATR(14), describes direction and separation. Positive Trend is an entry gate. |
| Momentum | 20-day rate of change describes recent price movement. |
| Volume | OBV change normalized by typical volume asks whether volume supports price direction. |
| Volatility | ATR(14)/close percentile describes the current volatility regime and gates entries above the 90th percentile. |
| GWIP | Gap-Weighted Intraday Pressure multiplies `tanh(abs(Open - Previous Close) / Previous ATR)` by `tanh((Close - Open) / Previous ATR)`. |

I experimented with GWIP to examine whether an opening gap and that session's price pressure could add another daily perspective. The components multiply; they are not additive. The Development + Validation study found a Momentum-Volume Pearson correlation of 0.8372. Validation return was +0.26% with GWIP and -0.25% without it, but the full model made only three Validation trades. This is a small descriptive sample, not evidence that GWIP reliably predicts returns. The [GWIP study](reports/GWIP_STUDY.md) and [bucket data](reports/gwip_bucket_analysis.csv) contain the methods and findings.

All five normalized factor scores have equal 20% default weights. The decision engine combines them into a score and records a rule-based explanation for each signal. The Historical Date Explorer uses actual factor calculations and the existing engine to inspect warmed-up Development and Validation dates, including the five scores and GWIP decomposition. It excludes the final-test holdout.

## Strategy and risk

From flat, BUY requires score >= +0.25, positive Trend, and a Volatility percentile <= 0.90. A held position exits when score <= -0.10 or the ATR stop is crossed. Signals use the completed close; entries and score exits are modeled at the next session's open. QuantX is long-only, holds one position, and does not pyramid.

Position sizing plans risk of 0.5% of pre-entry equity at an initial stop 2 x ATR(14) from entry, including configured costs. Cash and 95% exposure cap the size. At a 10% peak-to-trough drawdown, new entries are blocked and an open position is scheduled for next-open liquidation. A stop gap can make realized loss exceed the planned 0.5%; in Development + Validation, the largest observed losing trade was 1.071 times planned risk. The 10% threshold was not reached in that sample. The 2% monthly target is a reporting benchmark only, not a guaranteed return or per-trade take-profit.

## Backtest evidence

These are the existing historical results with assumed 5 bp commission and 5 bp slippage per side. Buy-and-hold uses the same period and cost assumptions.

| Period | Return (QuantX / B&H) | Trades / win rate | Max DD (QuantX / B&H) |
|---|---:|---:|---:|
| Development | +2.81% / +12.66% | 8 / 37.50% | -2.53% / -24.44% |
| Validation | +0.26% / +29.13% | 3 / 33.33% | -1.47% / -11.81% |
| Final test | -0.99% / -22.04% | 2 / 0.00% | -1.20% / -26.90% |

QuantX underperformed buy-and-hold in Development and Validation. Average strategy exposure was 6.64%, 5.63%, and 1.40% across the three periods, compared with 99.94%, 99.96%, and 99.84% for buy-and-hold. The lower observed drawdowns came with much lower exposure. Two final-test trades do not establish reliable downside protection. Costs are simulation assumptions; daily bars do not establish actual intraday fills or liquidity. The final test was reported, not used to tune parameters.

## Limitations and deliberate scope

This is one instrument, one market, and daily historical data. Momentum and Volume overlap; the trade sample is too small for strong conclusions. Adjusted Yahoo data may be revised. Taxes, market impact, and brokerage execution are not modeled or independently verified.

I left out multiple stocks to keep the evaluation focused; F&O to avoid contract, expiry, and leverage complexity; intraday trading to retain the daily-data scope; additional indicators to avoid unnecessary duplication; and LLM-based decisions so the trading rules remain deterministic and explainable.

## AI use

- **Used for:** reviewing the brief and repository, assisting implementation and audits, empirical analysis, and drafting project documentation.
- **What went wrong:** AI initially suggested an inferred Plotly chart encoding; AppTest exposed a rendering exception.
- **Correction:** I changed the chart to explicit Plotly field mappings, then reran the dashboard check successfully.
- **Rejected or qualified:** I did not add a hard per-trade take-profit or make broad factor-performance claims because the evidence did not support them. I present commission and slippage as assumptions, not verified exchange charges.

The [AI usage log](AI_USAGE_LOG.md) records the full account.

---

Live application: [quantx-research.streamlit.app](https://quantx-research.streamlit.app/)  |  Source: [github.com/YogitaBhandari09/QuantX](https://github.com/YogitaBhandari09/QuantX)
