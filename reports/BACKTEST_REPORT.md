# Backtest report

Data source: `data\raw\RELIANCE_NS.csv`. Adjusted OHLC requested from yfinance when downloaded. This is third-party data, not exchange-certified.
Known cache provenance: Yahoo Finance via yfinance 1.9.0; RELIANCE.NS; daily interval; five-year period; `auto_adjust=True`; downloaded 2026-12-27. The source file has 1,236 rows before the two flagged zero-volume bars are excluded.
Coverage: 2021-12-24 to 2026-12-24 (1234 valid rows). Cleaning counts: `{'invalid_dates': 0, 'duplicate_dates': 0, 'rows_dropped_missing': 0, 'rows_dropped_invalid_ohlc': 0, 'rows_dropped_zero_volume_flat': 2}`.
Ticker/market: RELIANCE.NS / NSE India. Assumed commission 5 bp, slippage 5 bp, other fees 0 bp per side (10 bp all-in).

## Chronological split results

Metrics below are computed by the run; no result is embedded in code.

| Period | Rows | Dates | Strategy return | Buy-hold return | CAGR | Trades | Win rate | Close DD | Intraday DD | Sharpe | Costs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| development | 740 | 2021-12-24–2024-12-23 | 2.81% | 12.66% | 0.93% | 8 | 37.50% | -2.53% | -2.57% | 0.42 | ₹2,187 |
| validation | 247 | 2024-12-24–2025-12-22 | 0.26% | 29.13% | 0.26% | 3 | 33.33% | -1.47% | -1.56% | 0.18 | ₹812 |
| final_test | 247 | 2025-12-23–2026-12-24 | -0.99% | -22.04% | -0.99% | 2 | 0.00% | -1.20% | -1.20% | -1.03 | ₹577 |

## Validation factor ablation

                      model  total_return      cagr  win_rate  trade_count   avg_winner    avg_loser  profit_factor  max_drawdown  max_intraday_drawdown    sharpe   sortino  annualized_volatility  average_holding_days  average_trade_pnl  average_exposure  total_costs  months_meeting_target  months_reported
                   all five      0.002578  0.002594  0.333333            3 11046.783829 -4234.564560       1.304359     -0.014739              -0.015576  0.179515  0.266642               0.015343             49.000000         859.218237          0.056338   811.814275                      0               12
              without trend      0.008510  0.008563  0.250000            4 20898.050334 -4129.448028       1.686912     -0.014740              -0.015458  0.546687  0.842468               0.016115             41.750000        2127.426562          0.068274  1073.088713                      0               12
           without momentum      0.001096  0.001103  0.333333            3 11046.783829 -4975.343256       1.110153     -0.017853              -0.018689  0.083101  0.119146               0.014821             47.000000         365.365773          0.056373   831.439436                      0               12
without volume_accumulation     -0.001512 -0.001522  0.250000            4 10949.882217 -4154.052500       0.878651     -0.015620              -0.016452 -0.089145 -0.129412               0.015967             39.250000        -378.068820          0.059508  1070.679188                      0               12
  without volatility_regime      0.006111  0.006149  0.666667            3  5545.616144 -4980.418514       2.226968     -0.011922              -0.012233  0.453795  0.673128               0.013967             47.333333        2036.937925          0.051566   781.868953                      0               12
       without gap_pressure     -0.002483 -0.002499  0.250000            4 10949.882217 -4477.705295       0.815141     -0.016591              -0.017423 -0.154442 -0.223622               0.015697             38.000000        -620.808417          0.057527  1065.570210                      0               12

## Validation cost sensitivity

 commission_bps_per_side  slippage_bps_per_side  other_fees_bps_per_side  all_in_cost_bps_per_side  total_return     cagr  win_rate  trade_count   avg_winner    avg_loser  profit_factor  max_drawdown  max_intraday_drawdown   sharpe  sortino  annualized_volatility  average_holding_days  average_trade_pnl  average_exposure  total_costs  months_meeting_target  months_reported
                       5                    5.0                      0.0                      10.0      0.002578 0.002594  0.333333            3 11046.783829 -4234.564560       1.304359     -0.014739              -0.015576 0.179515 0.266642               0.015343                  49.0         859.218237          0.056338   811.814275                      0               12
                      10                    5.0                      0.0                      15.0      0.001983 0.001995  0.333333            3 10492.177519 -4254.735419       1.233000     -0.014606              -0.015414 0.142474 0.210356               0.015031                  49.0         660.902227          0.054971  1184.438883                      0               12
                      20                    5.0                      0.0                      25.0      0.000952 0.000958  0.333333            3  9511.748302 -4279.964198       1.111195     -0.014195              -0.014952 0.074918 0.109266               0.014384                  49.0         317.273302          0.052119  1869.770456                      0               12

## Risk and benchmark notes

Risk budget is 0.50% of current equity at the planned stop; stop gaps can exceed it. Drawdown lockout threshold is 10%; monthly target is 2% and is reporting-only. No hard take-profit or per-trade target/R multiple is used.

Zero-volume policy: the flat-OHLC rows dated 2025-03-18 and 2026-01-15 are excluded by cleaning (`rows_dropped_zero_volume_flat` in the cleaning counts). If kept, each has zero OBV increment and zero GWIP; zero true range would reduce Wilder ATR by 1/14 and change the following normalized factors. No missing prices are synthesized.

Observed anomaly diagnostics:
- 2025-03-18: OBV increment 0.0; ATR before 24.1797, ATR if retained 22.4526; GWIP on row 0.000000. Next session 2025-03-19 GWIP is 2.20442954e-02 with exclusion versus 2.54727384e-02 if retained.
- 2026-01-15: OBV increment 0.0; ATR before 26.6887, ATR if retained 24.7824; GWIP on row 0.000000. Next session 2026-01-16 GWIP is -1.03018442e-08 with exclusion versus -1.19469848e-08 if retained.

The monthly/yearly profit CSVs report ending equity, rupee profit and return. `split_metrics.csv` includes Sortino (zero minimum acceptable return), annualized volatility, profit factor, average trade P&L, average winners/losers, exposure, costs and monthly target counts. `decision_history_final_test.csv` records each next-open execution with its prior signal date, action, factor scores/readings, threshold and execution open. Correlation uses development data only. Metrics are sample dependent; no profitability claim is made.
Final-test drawdown lockout triggered: no; monthly target: 2.0% reporting-only.
Development-period factor pairs with |correlation| ≥ 0.70: momentum/volume_accumulation (+0.82)
