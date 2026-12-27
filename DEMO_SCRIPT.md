# QuantX hackathon demo

## Exact startup commands (Windows PowerShell)

From a PowerShell window at the repository root:

```powershell
Set-Location 'D:\Projects(Major)\QuantX'
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
streamlit run app\streamlit_app.py
```

The CLI validates/cleans the cached CSV, calculates factors, evaluates the chronological splits, and regenerates reports under `reports\`. It does not download data with these commands. The dashboard opens in a browser; use the actions below. If packages are not installed, first run `python -m pip install -r requirements.txt`.

## Four-to-five-minute presentation

### 0:00–0:35 — Problem and motivation

“QuantX is an explainable daily research system for RELIANCE.NS on NSE India. It turns adjusted OHLCV into a BUY, SELL, or STAY OUT signal and simulates a risk-controlled strategy. It is a historical simulation: it does not connect to a broker or execute live trades.”

**Dashboard action:** On **Overview**, point to the latest available data date, latest data decision, and its reason. State that the displayed decision uses the last completed historical session and is not a live quote or order.

### 0:35–1:20 — Why five factors

“The five factors cover trend, momentum, volume accumulation, volatility regime, and gap-weighted intraday pressure. The first two describe price direction at different horizons; volume adds participation; volatility can restrain exposure to noisy regimes; GWIP measures the overnight gap together with that session’s open-to-close pressure. All scores are bounded and the configured weights are equal.”

**Dashboard action:** Point to the five score rows on **Overview**, then open **Factor Analysis** to show score contributions and the development-period correlation heatmap. Note the observed development momentum/volume correlation of about +0.82: it signals overlap, and is a reason for further study, not an automatic deletion rule.

### 1:20–2:05 — Architecture and one decision

“The pipeline is data loading and validation, causal indicator/factor calculation, state-aware decision rules, next-open backtesting, and reporting. The signal is calculated after a close. A BUY is modeled at the next session open, so the actual entry price is not known when the signal is shown.”

**Dashboard action:** Open **Trading Decisions**. Read the signal date, score, threshold, rule explanation, and factor readings. If the signal is not BUY, point out that the app omits a proposed entry and does not invent a position. If it is BUY, identify the reference-close entry, stop, quantity, and planned risk as estimates only; actual sizing uses the next open and prior-session ATR.

### 2:05–2:55 — Risk-management demonstration

“Position sizing targets 0.5% of equity at the initial stop and also observes cash and a 95% exposure cap. The protective stop is two ATR from entry. If price opens below a stop, the simulation exits at the open, so realized loss can exceed the plan. A 10% drawdown lockout blocks new entries and schedules liquidation at the next open.”

**Dashboard action:** Open **Risk Dashboard**. Show planned-risk settings, maximum observed drawdown, and the gap-risk notice. Clarify that the historical periods never triggered the 10% lockout; deterministic tests cover that path. All portfolio figures are simulated.

### 2:55–3:55 — Historical evaluation

“The data is split chronologically into development, validation, and a final holdout. In development QuantX returned +2.81% versus buy-and-hold +12.66%; validation was +0.26% versus +29.13%; final holdout was -0.99% versus -22.04%. The lower drawdown came with much lower exposure and substantial underperformance in the first two periods. Validation has only three trades, so these are not strong statistical conclusions.”

**Dashboard action:** Open **Backtest Performance** for the historical final-test curve, then **Research & Validation** for split metrics, benchmark, leave-one-factor-out results, and commission sensitivity. Mention GWIP omission reduced validation return to about -0.25%, while removing volatility raised it to about +0.61%; do not call either factor proven or useless from three trades.

### 3:55–4:35 — Limits and next improvements

“This is a one-stock, daily-bar study using third-party adjusted prices. Slippage and commissions are modeled assumptions; daily bars cannot reveal intraday order or liquidity. The final holdout has two trades. Next I would collect independent periods and instruments, verify fees and execution assumptions, and pre-register a small set of hypotheses before another evaluation. I would not select a model from this small sample.”

**Dashboard action:** Return to **Overview** and point to source, data date, and the historical-simulation label. Close by stating that no return is guaranteed.

## Likely judge questions and accurate answers

1. **Why five factors?** They represent complementary views: trend and momentum from price, volume accumulation, volatility regime, and gap/intraday pressure. Five is a design choice, not a proven optimum; momentum and volume are correlated.
2. **Why GWIP?** It combines absolute overnight gap size relative to prior ATR with signed open-to-close pressure, `tanh(|gap/ATR|) × tanh((close-open)/ATR)`. It is intended to capture a gap and its same-session pressure together. Its validation ablation was negative when omitted, but only three baseline validation trades make that evidence weak.
3. **Why EMA 20/50?** They provide a medium/long daily trend comparison with different smoothing horizons. They were retained as a transparent baseline, not selected by unrestricted optimization; the bounded EMA alternatives were not enough to justify a change.
4. **Why ROC?** Twenty-session rate of change gives a direct, dimensionless price-momentum measure. It is bounded with `tanh(ROC/scale)` so outliers do not dominate the combined score.
5. **Why OBV?** On-balance volume accumulates volume according to the sign of close-to-close movement. The implementation compares its 20-session change with typical volume to create a bounded participation score. It is noisy and highly correlated with momentum in this sample.
6. **Why ATR?** ATR summarizes true range, including gaps. It scales the trend and GWIP inputs, defines the 2×ATR protective stop, and informs position sizing. It does not predict the next loss or guarantee a stop fill.
7. **Why does the strategy underperform buy-and-hold?** It spent little time invested (about 6.6% average development exposure and 5.6% validation exposure) and missed much of the strong development/validation rise. It reduced historical volatility and drawdown but sacrificed return; that tradeoff is not automatically favorable.
8. **Why so few trades?** Entry requires a positive trend, permitted volatility, sufficient combined score, and completed factor warm-up. The trend gate was the most common first blocker in the signal audit; additional candidate days occurred while a long was already open. Only 8, 3, and 2 positions closed in the three respective periods.
9. **How is look-ahead bias prevented?** Each decision uses factors available at a completed close and the backtest applies it at the next open. Stops use ATR from the prior signal session. Development/validation/final-test splits are chronological; the final period is not used for selection.
10. **How is position size calculated?** The risk budget is equity × 0.5%. Per-share risk is entry-to-stop distance plus the configured entry and exit cost allowance. Shares are the minimum permitted by risk budget, cash, and the 95% exposure cap, rounded down to whole shares.
11. **How are gaps handled?** If the open is at or below the stop, the modeled exit is at the open, which may be worse than the stop. If the open is above it but the daily low crosses the stop, the model uses the stop price. Real fills can differ, and daily OHLC does not show the intraday path.
12. **Why adjusted OHLC?** The cached source came from Yahoo Finance with adjusted OHLC requested to account for corporate actions in a consistent historical series. It is third-party data, not exchange-certified, and adjustments can differ from executable prices.
13. **How are transaction costs modeled?** Baseline uses 5 bp commission plus 5 bp slippage per side, with 0 bp other fees; costs are charged on entry and exit notionals. Commission sensitivity tests 5, 10, and 20 bp per side plus configured slippage. These are assumptions, not a verified broker or statutory tariff.
14. **How is the model evaluated?** Chronological 60/20/20 development, validation, and final holdout runs report returns and risk metrics against same-period buy-and-hold. Validation includes factor ablation and cost sensitivity. Results are descriptive; 8/3/2 trades are too few for strong statistical claims.
15. **What would you improve next?** Gather more independent out-of-sample periods and multiple instruments; improve execution and cost realism; analyze the momentum-volume overlap; define pre-registered hypotheses and uncertainty intervals; and only then evaluate a controlled change. Do not tune to the final holdout.

## Optional 15-minute finalist call: controlled config demonstration

The repository baseline is `entry_threshold: float = 0.25` in `quantatrade/config.py`. If demonstrating a live edit, explain that it is temporary and is not an adopted model change. In the editor change only `0.25` to `0.30`, save, then from PowerShell run:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
```

Compare the changed split metrics with the baseline printed before the edit. To restore the baseline, return the value to `0.25`, save, and rerun the same CLI command. If the dashboard is open, stop it with Ctrl+C and restart `streamlit run app\streamlit_app.py`. Do not treat either run as evidence for choosing parameters, and do not change the raw CSV.
