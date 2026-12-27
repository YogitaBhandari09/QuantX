# Final performance summary

## Scope and interpretation

These are the existing baseline run results, generated with the unchanged five-factor configuration. Development and validation were used for research and selection; final-test results are reported as the already generated holdout evaluation, not as a tuning target. This is a historical single-stock simulation, not live brokerage execution or a return forecast. The strategy sample has only 8 development, 3 validation, and 2 final-test trades, so it cannot support strong statistical conclusions.

## Strategy and buy-and-hold results

All returns use the same starting capital and the same assumed 5 bp commission plus 5 bp slippage per side. Buy-and-hold means a cash-funded purchase at the first open and liquidation at the final close of each split.

| Period | Strategy return | Buy-and-hold return | Strategy max drawdown | Buy-and-hold max drawdown | Strategy trades | Strategy win rate | Strategy costs | Buy-and-hold costs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | +2.81% | +12.66% | -2.53% | -24.44% | 8 | 37.50% | ₹2,187 | ₹2,125 |
| Validation | +0.26% | +29.13% | -1.47% | -11.81% | 3 | 33.33% | ₹812 | ₹2,291 |
| Final holdout | -0.99% | -22.04% | -1.20% | -26.90% | 2 | 0.00% | ₹577 | ₹1,777 |

| Period | Strategy CAGR | Buy-and-hold CAGR | Strategy annualized volatility | Buy-and-hold annualized volatility | Strategy Sharpe | Buy-and-hold Sharpe | Strategy Sortino | Buy-and-hold Sortino | Strategy average exposure | Buy-and-hold average exposure |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 0.93% | 4.06% | 2.32% | 22.62% | 0.42 | 0.29 | 0.67 | 0.42 | 6.64% | 99.94% |
| Validation | 0.26% | 29.34% | 1.53% | 19.51% | 0.18 | 1.44 | 0.27 | 2.37 | 5.63% | 99.96% |
| Final holdout | -0.99% | -22.00% | 0.99% | 24.76% | -1.03 | -0.88 | -1.23 | -1.31 | 1.40% | 99.84% |

QuantX materially underperformed buy-and-hold in development and validation. In the final holdout both strategies lost money; QuantX lost less while holding much less exposure. Lower drawdown is not by itself proof of a superior strategy: the strategy also gave up substantial participation in the development and validation advances.

## Factors and ablation

All five factors have a configured weight of 20%. The development-period correlation between momentum and volume accumulation is **+0.824**, a strong overlap signal. It does not establish that one factor should be removed. Factor correlations are period-specific; the independent audit also reports validation values.

Validation leave-one-factor-out total returns:

| Validation model | Return | Trades | Readout |
|---|---:|---:|---|
| All five factors | +0.26% | 3 | Baseline |
| Without trend | +0.85% | 4 | Better in this small sample |
| Without momentum | +0.11% | 3 | Slightly lower |
| Without volume accumulation | -0.15% | 4 | Lower |
| Without volatility regime | +0.61% | 3 | Better in this small sample |
| Without GWIP | -0.25% | 4 | Lower |

GWIP omission reduced validation return by about 0.51 percentage points versus the full model. Volatility omission increased it by about 0.35 percentage points. Those one-year results have three baseline trades and are not adequate grounds for factor removal or weight changes. No factor or threshold was changed.

## Risk and cost notes

- Planned position risk is 0.5% of pre-entry equity at the initial stop, including the configured cost assumption. Maximum observed planned risk was 0.500%; there were no planned-budget breaches.
- Planned risk is not a guarantee on realized loss. A development gap stop lost 1.071 times its planned risk because the opening price was below the stop.
- Baseline charges are 5 bp commission plus 5 bp slippage per side and 0 bp other fees. Total strategy costs were ₹2,187 in development, ₹812 in validation, and ₹577 in final test.
- Stop assumptions use daily OHLC: a gap through the stop fills at the open; otherwise a low through the stop fills at the stop. Daily bars cannot confirm intraday sequence, liquidity, or actual slippage.
- The 10% drawdown lockout did not trigger on these real periods. Synthetic tests exercise its entry-lock and next-open liquidation behavior.

## Limitations

The final holdout contains two trades; all three strategy segments have sparse trades. Data is third-party adjusted OHLCV rather than exchange-certified. Transaction costs are assumptions and do not verify statutory or broker charges. Daily bars omit intraday execution detail. Results do not imply future profitability or guaranteed capital preservation.
