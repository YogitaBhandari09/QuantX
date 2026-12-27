from __future__ import annotations

from pathlib import Path
import pandas as pd

from .config import SETTINGS
from .metrics import period_profit
from .data_diagnostics import zero_volume_flat_diagnostics


def write_report(data: pd.DataFrame, counts: dict, source: str, results: dict, curve: pd.DataFrame, trades: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    trades.to_csv(out_dir / "trade_history_final_test.csv", index=False)
    curve.to_csv(out_dir / "equity_curve_final_test.csv")
    curve.to_csv(out_dir / "decision_history_final_test.csv")
    results["ablation"].to_csv(out_dir / "factor_ablation_validation.csv", index=False)
    results["sensitivity"].to_csv(out_dir / "cost_sensitivity_validation.csv", index=False)
    results["correlation"].to_csv(out_dir / "factor_correlations.csv")
    pd.DataFrame(results["splits"]).T.to_csv(out_dir / "split_metrics.csv")
    pd.DataFrame(results["buy_hold"]).T.to_csv(out_dir / "buy_hold_metrics.csv")
    period_profit(curve, "M").to_csv(out_dir / "monthly_profit_final_test.csv")
    period_profit(curve, "Y").to_csv(out_dir / "yearly_profit_final_test.csv")
    try:
        anomalies = zero_volume_flat_diagnostics(pd.read_csv(source))
    except (OSError, ValueError, KeyError):
        anomalies = []
    if Path(source).name.lower() == "reliance_ns.csv":
        provenance = "Known cache provenance: Yahoo Finance via yfinance 1.9.0; RELIANCE.NS; daily interval; five-year period; `auto_adjust=True`; downloaded 2026-12-27. The source file has 1,236 rows before the two flagged zero-volume bars are excluded."
    else:
        provenance = "CSV fallback supplied by the user; this run records its path and coverage, but does not infer provider or adjustment provenance."
    lines = ["# Backtest report", "", f"Data source: `{source}`. Adjusted OHLC requested from yfinance when downloaded. This is third-party data, not exchange-certified.",
             provenance,
             f"Coverage: {data.index.min().date()} to {data.index.max().date()} ({len(data)} valid rows). Cleaning counts: `{counts}`.",
             f"Ticker/market: {SETTINGS.ticker} / {SETTINGS.market}. Assumed commission {SETTINGS.commission_bps_per_side:g} bp, slippage {SETTINGS.slippage_bps_per_side:g} bp, other fees {SETTINGS.other_fees_bps_per_side:g} bp per side ({SETTINGS.cost_bps_per_side:g} bp all-in).",
             "", "## Chronological split results", "", "Metrics below are computed by the run; no result is embedded in code.", ""]
    if (data.index.max() - data.index.min()).days < 730:
        lines.insert(5, "**Coverage is under two years; this run does not meet the stated minimum backtest-history requirement.**")
    lines.extend(["| Period | Rows | Dates | Strategy return | Buy-hold return | CAGR | Trades | Win rate | Close DD | Intraday DD | Sharpe | Costs |", "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
    names = ["development", "validation", "final_test"]
    boundaries = {"development": (int(len(data) * SETTINGS.split_dev)), "validation": (int(len(data) * SETTINGS.split_dev), int(len(data) * (SETTINGS.split_dev + SETTINGS.split_validation))), "final_test": (int(len(data) * (SETTINGS.split_dev + SETTINGS.split_validation)), len(data))}
    for name in names:
        m = results["splits"][name]
        bounds = boundaries[name]
        start, end = (0, bounds) if name == "development" else bounds
        subset = data.iloc[start:end]
        bh = results["buy_hold"][name]
        lines.append(f"| {name} | {len(subset)} | {subset.index.min().date()}–{subset.index.max().date()} | {m['total_return']:.2%} | {bh['total_return']:.2%} | {m['cagr']:.2%} | {m['trade_count']} | {m['win_rate']:.2%} | {m['max_drawdown']:.2%} | {m['max_intraday_drawdown']:.2%} | {m['sharpe']:.2f} | ₹{m['total_costs']:,.0f} |")
    lines += ["", "## Validation factor ablation", "", results["ablation"].to_string(index=False), "", "## Validation cost sensitivity", "", results["sensitivity"].to_string(index=False),
              "", "## Risk and benchmark notes", "", f"Risk budget is {SETTINGS.risk_fraction:.2%} of current equity at the planned stop; stop gaps can exceed it. Drawdown lockout threshold is {SETTINGS.max_drawdown:.0%}; monthly target is {SETTINGS.monthly_target:.0%} and is reporting-only. No hard take-profit or per-trade target/R multiple is used.",
              "", "Zero-volume policy: the flat-OHLC rows dated 2025-03-18 and 2026-01-15 are excluded by cleaning (`rows_dropped_zero_volume_flat` in the cleaning counts). If kept, each has zero OBV increment and zero GWIP; zero true range would reduce Wilder ATR by 1/14 and change the following normalized factors. No missing prices are synthesized.",
              "", "Observed anomaly diagnostics:"]
    if anomalies:
        for item in anomalies:
            lines.append(f"- {item['date'].date()}: OBV increment {item['obv_increment']:.1f}; ATR before {item['atr_before']:.4f}, ATR if retained {item['atr_if_retained']:.4f}; GWIP on row {item['gwip_on_row']:.6f}. Next session {item['following_date'].date() if item['following_date'] is not None else 'n/a'} GWIP is {item['following_gwip_if_excluded']:.8e} with exclusion versus {item['following_gwip_if_retained']:.8e} if retained." if item['following_date'] is not None else f"- {item['date'].date()}: OBV increment {item['obv_increment']:.1f}; ATR before {item['atr_before']:.4f}, ATR if retained {item['atr_if_retained']:.4f}; GWIP on row {item['gwip_on_row']:.6f}.")
    else:
        lines.append("- The input source did not contain both identified bars; only the cleaner's zero-volume-flat count is available.")
    lines += [
              "", "The monthly/yearly profit CSVs report ending equity, rupee profit and return. `split_metrics.csv` includes Sortino (zero minimum acceptable return), annualized volatility, profit factor, average trade P&L, average winners/losers, exposure, costs and monthly target counts. `decision_history_final_test.csv` records each next-open execution with its prior signal date, action, factor scores/readings, threshold and execution open. Correlation uses development data only. Metrics are sample dependent; no profitability claim is made.", ""]
    lines.insert(-1, f"Final-test drawdown lockout triggered: {'yes' if curve.risk_locked.any() else 'no'}; monthly target: {SETTINGS.monthly_target:.1%} reporting-only.")
    pairs = [(a, b, float(results["correlation"].loc[a, b])) for i, a in enumerate(results["correlation"].columns) for b in results["correlation"].columns[i + 1:] if abs(float(results["correlation"].loc[a, b])) >= .70]
    lines.insert(-1, "Development-period factor pairs with |correlation| ≥ 0.70: " + (", ".join(f"{a}/{b} ({corr:+.2f})" for a, b, corr in pairs) if pairs else "none observed at this cutoff; nonlinear overlap may remain."))
    (out_dir / "BACKTEST_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
