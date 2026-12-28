# QuantX hackathon demo

## PowerShell startup

From the repository root, after installing `requirements.txt` and providing the local historical CSV:

```powershell
Set-Location 'D:\Projects(Major)\QuantX'
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
streamlit run app\streamlit_app.py
```

The CLI validates the CSV, evaluates chronological splits, and refreshes reports under `reports\`. These commands use the supplied file and do not request a download. Streamlit opens the research dashboard in a browser.

## 3:30–4:00 recording script

### 0:00–0:35 — Problem and motivation

“QuantX is an explainable daily research system for RELIANCE.NS on NSE India. It turns historical adjusted OHLCV into BUY, SELL, or STAY OUT decisions, then evaluates a predefined risk-managed simulation. The dashboard shows why each signal occurred. QuantX is not a live quote service and does not place brokerage orders.”

**Show:** Overview tab. Point to the latest data date and its actual action and explanation. State that the history ends on 24 December 2026.

### 0:35–1:15 — Five factors and GWIP

“The five equal-weight inputs are trend from EMA 20/50, 20-session rate of change, 20-session OBV change, ATR-based volatility regime, and Gap-Weighted Intraday Pressure. GWIP multiplies bounded overnight-gap magnitude by bounded signed open-to-close pressure. The idea is to describe how a session behaved around a gap; it is a hypothesis, not proven alpha.”

**Show:** Factor Analysis tab. Point to the five scores and the development-period correlation heatmap. Mention observed momentum-volume correlation of about +0.82 as possible overlap, not proof that a factor should be dropped.

### 1:15–2:00 — Actual BUY and STAY OUT

“Here is a real development BUY. After the 8 April 2022 close, the score was +0.531 against a +0.25 threshold; trend was positive and volatility passed. The model entered 94 shares at the 11 April next open, ₹1,177.59. Its initial stop was ₹1,127.25. A score exit was signalled after the 5 May close and filled at the 6 May open. Net result after modeled costs was ₹297.50.”

“In validation, after the 24 December 2024 close, the score was -0.3818 and trend was -0.9451. The actual reason was ‘Trend confirmation failed’; no entry was taken.”

**Show:** Open [Decision Anatomy](docs/DECISION_ANATOMY.md) or explain the documented exact readings. Emphasize signal date versus next-open execution date. Do not suggest these examples represent the average trade.

### 2:00–2:45 — Dashboard and historical evaluation

“The dashboard separates the latest available-data signal from historical simulated trades. Performance and risk pages use final-holdout history; Research & Validation shows chronological split metrics, five-factor ablation, and cost sensitivity. Development return was +2.81% versus buy-and-hold +12.66%; validation was +0.26% versus +29.13%; final test was -0.99% versus -22.04%. QuantX was much less exposed and underperformed during the rising development and validation periods.”

**Show:** Backtest Performance for the equity and drawdown curves, then Research & Validation for the split table. State the actual trade counts: 8, 3, and 2.

### 2:45–3:25 — Risk management and limits

“Sizing targets 0.5% of equity at the initial 2-ATR stop, including modeled round-trip cost allowance, and is capped by cash and 95% exposure. An open below the stop is modeled at that open, so realized risk can exceed the plan. A 10% peak-to-trough drawdown threshold blocks new entries and schedules liquidation at the next open. It was not triggered in these historical periods.”

**Show:** Risk Dashboard and its gap-risk notice. Mention the two excluded zero-volume flat-OHLC records and that the source is third-party adjusted daily data. The final test has only two trades, so the smaller drawdown does not establish reliable protection.

### 3:25–4:00 — Close

“QuantX makes the decision rules, costs, and risk assumptions visible. It does not guarantee returns. Next work should gather independent out-of-sample evidence and improve execution realism before changing the model. The current five-factor baseline remains unchanged because this sample does not justify selecting a different configuration.”

## Recording checklist

- [ ] Run the exact CLI command and confirm it completes before opening the dashboard.
- [ ] Start Streamlit and verify the page loads without an error banner.
- [ ] Keep the browser clear of personal tabs, notifications, terminals, and credentials.
- [ ] Show the actual data-as-of date and clearly identify the app as historical simulation.
- [ ] Use the exact BUY/EXIT and STAY OUT records documented in `docs/DECISION_ANATOMY.md`.
- [ ] Show performance, drawdown, exposure, and trade counts together; say the strategy underperformed buy-and-hold in development and validation.
- [ ] State that fees/slippage are assumptions and gaps can exceed planned stop risk.
- [ ] Keep the recording between 3 and 4 minutes; do not imply live brokerage execution.
- [ ] Upload as Unlisted to YouTube or to the intended Google Drive destination, then replace the README placeholder with the genuine link.

## Likely judge questions

1. **Why five factors?** They represent trend, momentum, volume participation, volatility regime, and gap/intraday pressure. Five is a transparent design choice, not an empirically proven optimum.
2. **Why GWIP?** It combines absolute overnight gap relative to prior ATR with signed open-to-close pressure. Its validation removal reduced return in this small sample, which is weak evidence rather than proof of alpha.
3. **Why EMA 20/50?** They give two transparent daily smoothing horizons for trend direction. They were retained as a baseline, not chosen by unrestricted final-test optimization.
4. **Why ROC?** Twenty-session rate of change is a direct price-momentum measure, bounded in the factor score to limit outlier influence.
5. **Why OBV?** It accumulates volume based on the sign of close-to-close movement. Here its 20-session change is normalized by typical volume; it is correlated with momentum in this sample.
6. **Why ATR?** ATR includes true range gaps and supports normalization, the 2-ATR stop, and position sizing. It does not predict future losses or guarantee a stop fill.
7. **Why underperform buy-and-hold?** Average exposure was about 6.6% in development and 5.6% in validation, so the strategy missed much of the rising market. Lower volatility and drawdown came with lower returns.
8. **Why so few trades?** A BUY needs factor warm-up, combined score at least 0.25, positive trend, and volatility percentile at most 90%; the strategy is long-only and allows only one position.
9. **How is look-ahead bias limited?** Signals use completed-session values and execute at the next open. Stop sizing uses prior-session ATR. Splits are chronological; final-test results are reported, not used to choose settings.
10. **How is size calculated?** Shares are bounded by equity × 0.5% planned risk divided by per-share stop distance plus modeled round-trip cost allowance, then capped by cash and 95% exposure and rounded down.
11. **How are gaps handled?** If the session opens through the stop, the simulated exit is at the open. Otherwise a daily low crossing the stop uses the stop price. Actual fills can differ.
12. **Why adjusted OHLC?** The supplied Yahoo Finance history requested adjusted daily OHLC for a consistent corporate-action-adjusted series. It is third-party and not exchange-certified; those prices may not equal executable prices.
13. **How are costs modeled?** Baseline is 5 bp commission plus 5 bp slippage per side and 0 bp other fees. Validation sensitivity uses 5, 10, and 20 bp commission per side plus configured slippage. These are assumptions, not verified tariffs.
14. **How is it evaluated?** Chronological 60/20/20 development, validation, and final-test splits are compared with same-period cash-funded buy-and-hold. Validation includes five leave-one-factor-out runs and cost sensitivity.
15. **What next?** Collect independent out-of-sample periods, verify execution and fees, investigate factor overlap, and pre-register a bounded hypothesis before any further model selection.

## Optional finalist call: temporary configuration demonstration

`quantatrade/config.py` currently sets `entry_threshold: float = 0.25`. If asked to demonstrate a small live edit, first show the baseline value and results, change only `0.25` to `0.30`, save, and rerun:

```powershell
python -m quantatrade.cli run --input data/raw/RELIANCE_NS.csv
```

Label this as a temporary demonstration, not an adopted strategy change or evidence for selecting a threshold. Restore `0.25`, save, and rerun. If the app is running, stop it with Ctrl+C and restart `streamlit run app\streamlit_app.py`.
