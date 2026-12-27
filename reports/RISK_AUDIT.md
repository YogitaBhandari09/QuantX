# Risk-management audit (development + validation only)

This audit uses only development and validation observations. The final 20% holdout is excluded.

Planned sizing uses 0.50% of pre-entry equity and includes configured transaction costs in per-share stop risk. This is a planned risk budget; it cannot constrain losses after a stop gap, execution slippage beyond the assumed bps, or unmodeled charges.

Observed planned-risk maximum: 0.500% of pre-entry equity. Planned-risk limit breaches: 0. Largest realized losing trade / planned risk: 1.071x. Total modeled trade costs: ₹2,998.99. Cost reconciliation error max: ₹0.00000000.

10% drawdown threshold: no real development/validation breach (largest observed intraday -1.56%). Entry lockout is tested with deterministic synthetic regression data; real history does not validate the response after an actual 10% breach.

Execution assumptions: signal after close, entry/score exit at next open, ATR stop from prior signal-session ATR, gap below stop fills at open, low through stop fills at stop, stop precedence over score exit, final open position is settled at final close for segment metrics. No day bar reveals intraday event order or liquidity. Slippage is a bps cost, not a price adjustment.

Trade rows below show planned risk separately from actual net P&L and costs. `SIGNAL_FREQUENCY.csv` contains exit reason counts.

| Period | Entry | Exit | Holding days | Reason | Planned risk ₹ | Planned risk % | Net P&L ₹ | Loss / planned risk | Costs ₹ |
|---|---|---|---:|---|---:|---:|---:|---:|---:|
| development | 2022-04-11 | 2022-05-06 | 25 | score_exit | ₹4,948.62 | 0.495% | ₹297.50 | 0.000x | ₹221.91 |
| development | 2022-06-10 | 2022-06-13 | 3 | atr_stop | ₹4,992.96 | 0.499% | ₹-4,992.96 | 1.000x | ₹175.97 |
| development | 2022-08-12 | 2022-09-22 | 41 | atr_stop | ₹4,939.63 | 0.496% | ₹-4,939.63 | 1.000x | ₹218.19 |
| development | 2022-11-07 | 2023-01-12 | 66 | atr_stop | ₹4,949.49 | 0.500% | ₹-4,949.49 | 1.000x | ₹230.75 |
| development | 2023-05-03 | 2023-08-30 | 119 | score_exit | ₹4,908.60 | 0.498% | ₹11,995.28 | 0.000x | ₹314.50 |
| development | 2023-11-30 | 2024-05-06 | 158 | score_exit | ₹4,968.22 | 0.498% | ₹41,422.53 | 0.000x | ₹463.06 |
| development | 2024-07-15 | 2024-07-22 | 7 | atr_stop_gap | ₹5,190.53 | 0.500% | ₹-5,560.28 | 1.071x | ₹248.34 |
| development | 2024-09-05 | 2024-09-06 | 1 | atr_stop | ₹5,130.52 | 0.497% | ₹-5,130.52 | 1.000x | ₹314.47 |
| validation | 2025-04-04 | 2025-04-04 | 0 | atr_stop | ₹4,980.42 | 0.498% | ₹-4,980.42 | 1.000x | ₹256.14 |
| validation | 2025-05-06 | 2025-08-01 | 87 | score_exit | ₹4,911.54 | 0.494% | ₹-3,488.71 | 0.710x | ₹209.53 |
| validation | 2025-10-23 | 2025-12-22 | 60 | end_of_data_close | ₹4,939.23 | 0.498% | ₹11,046.78 | 0.000x | ₹346.15 |
