# QuantX decision anatomy

These records were reproduced from the checked-in `data/raw/RELIANCE_NS.csv` with the current baseline configuration and the project's chronological split, factor, decision, risk-sizing, and backtest code. Development and validation are used for these examples; final-test data is excluded. The trade row and decision curve are in-memory results of that reproducible run because the repository persists detailed trade/decision CSVs for the final-test period only.

## Example A — development BUY to EXIT

| Event | Date and evidence |
|---|---|
| Signal | **BUY after close, 8 Apr 2022.** Score **+0.5311**, above the +0.25 entry threshold. The recorded reason is “Score +0.53 meets +0.25; trend is positive and volatility is permitted.” |
| Factor scores at signal | Trend **+0.8813**; momentum **+0.7324**; volume accumulation **+0.3654**; volatility regime **+0.5000**; GWIP **+0.1766**. Equal weights are 20% each. |
| Entry | **11 Apr 2022**, next session open **₹1,177.5866**. The next open is the modeled execution price, not known at signal time. |
| Position and stop | **94 shares**; initial stop **₹1,127.2465** (entry less 2 × signal-session ATR). Planned stop risk incl. modeled round-trip costs: **₹4,948.62**, approximately 0.5% of ₹1,000,000 initial equity. |
| Exit signal | **SELL after close, 5 May 2022**; score **-0.1041** crossed the -0.10 exit threshold. |
| Exit fill | **6 May 2022**, next session open **₹1,183.1122**; exit reason `score_exit`. |
| P&L | Gross **+₹519.41**; total transaction costs **₹221.91**; net **+₹297.50**. |

At the configured 5 bp commission and 5 bp slippage per side, the reported ₹221.91 combined costs split evenly: **₹110.95 commission** and **₹110.95 modeled slippage** across both sides. Other fees are configured at 0 bp. The trade's actual net result was about **+0.03% of initial portfolio equity**; this one trade is not evidence of consistent profitability.

## Example B — validation STAY OUT

The signal after the **24 Dec 2024** close was evaluated for the **26 Dec 2024** next-session decision row (25 Dec was not a session in the input). The recorded decision was **STAY OUT** with score **-0.3818**. Factor scores were trend **-0.9451**, momentum **-0.5102**, volume accumulation **-0.2078**, volatility regime **-0.2460**, and GWIP **+0.0000**.

Recorded reason: **“Trend confirmation failed (trend score -0.95).”** This matches the entry logic: while flat, a BUY requires the combined score to meet the entry threshold and the trend factor to be positive; this trend score was negative. This is a genuine rule-blocked signal, not a hypothetical or retrospectively selected trade.

## Reading the dates correctly

Decisions are made after a completed daily close. Score-based entries and exits are modeled at the next available session open. Stops are separately tested against the session open and low; an open through the stop is modeled at the open. These are historical simulation fills, not actual brokerage executions. Signal readings above refer to the prior completed session, while entry/exit prices refer to the later execution session.
