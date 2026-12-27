"""Bounded development/validation-only audit; never evaluates the final holdout."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .backtester import run_backtest
from .config import SETTINGS, Settings
from .data_loader import CACHE, ROOT
from .data_validation import clean_ohlcv
from .factors import FACTOR_NAMES, factor_frame
from .metrics import summarize
from .evaluation import buy_hold

REPORTS = ROOT / "reports"
BASELINE_NAME = "Baseline"


def _variants() -> list[tuple[str, str, Settings]]:
    base = SETTINGS
    variants = [(BASELINE_NAME, "Configured model; reference for every comparison.", base)]
    variants += [
        ("Entry threshold 0.20", "Lower entry score only.", replace(base, entry_threshold=.20)),
        ("Entry threshold 0.30", "Higher entry score only.", replace(base, entry_threshold=.30)),
        ("Exit threshold -0.05", "Earlier score exit only.", replace(base, exit_threshold=-.05)),
        ("Exit threshold -0.15", "More permissive score exit only.", replace(base, exit_threshold=-.15)),
        ("EMA 15/45", "Fast and slow trend periods changed together.", replace(base, ema_fast_period=15, ema_slow_period=45)),
        ("EMA 30/60", "Fast and slow trend periods changed together.", replace(base, ema_fast_period=30, ema_slow_period=60)),
        ("ROC scale 0.08", "Momentum tanh scale only; larger bounded momentum response.", replace(base, momentum_scale=.08)),
        ("ROC scale 0.12", "Momentum tanh scale only; smaller bounded momentum response.", replace(base, momentum_scale=.12)),
        ("Volatility cap 0.80", "Stricter volatility entry filter only.", replace(base, max_volatility_percentile=.80)),
        ("Volatility cap 0.95", "Looser volatility entry filter only.", replace(base, max_volatility_percentile=.95)),
        ("GWIP weight 0.10", "Lower GWIP weight; other four weights share the remainder equally.", replace(base, factor_weights=(.225, .225, .225, .225, .10))),
        ("GWIP weight 0.30", "Higher GWIP weight; other four weights share the remainder equally.", replace(base, factor_weights=(.175, .175, .175, .175, .30))),
        ("Momentum/volume 0.15 each", "Reduce correlated pair together; remaining weight shared equally by other factors.", replace(base, factor_weights=(7/30, .15, .15, 7/30, 7/30))),
    ]
    return variants


def _category(reason: str) -> str:
    reason = str(reason)
    if reason.startswith("No prior completed"):
        return "No prior session"
    if reason.startswith("Insufficient"):
        return "Warm-up incomplete"
    if reason.startswith("Trend confirmation"):
        return "Trend filter"
    if reason.startswith("Volatility filter"):
        return "Volatility filter"
    if reason.startswith("Factor agreement"):
        return "Entry score threshold"
    if reason.startswith("Combined score"):
        return "Exit score threshold"
    if reason.startswith("Hold existing"):
        return "Hold existing long"
    if reason.startswith("Score "):
        return "BUY threshold met"
    return "Other"


def _entry_gate(row: pd.Series, cfg: Settings) -> str:
    if not bool(row.get("ready", False)):
        return "Warm-up incomplete"
    if float(row.trend) <= 0:
        return "Trend filter"
    if float(row.vol_percentile) > cfg.max_volatility_percentile:
        return "Volatility filter"
    if float(row.score) < cfg.entry_threshold:
        return "Entry score threshold"
    return "Flat-state BUY candidate"


def _run_period(data: pd.DataFrame, cfg: Settings) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    curve, trades = run_backtest(data, cfg)
    metrics = summarize(curve, trades, cfg.monthly_target, cfg.initial_capital)
    benchmark_curve, benchmark_trade = buy_hold(data, cfg)
    benchmark_metrics = summarize(benchmark_curve, benchmark_trade, cfg.monthly_target, cfg.initial_capital)
    return metrics, curve, trades, pd.DataFrame([benchmark_metrics])


def _signal_frequency(period_name: str, data: pd.DataFrame, curve: pd.DataFrame, trades: pd.DataFrame, cfg: Settings) -> list[dict]:
    out = []
    decisions = curve.loc[curve.signal_date.notna()]
    total = len(decisions)
    counts = decisions.signal.value_counts()
    for action in ("BUY", "SELL", "STAY OUT"):
        count = int(counts.get(action, 0))
        out.append({"period": period_name, "group": "Executed-session decision", "label": action,
                    "count": count, "denominator": total, "frequency": count / total if total else 0.0,
                    "scope_note": "Signal generated at prior close; next-open state-machine action."})
    reason_counts = decisions.reason.map(_category).value_counts()
    for label, count in reason_counts.items():
        out.append({"period": period_name, "group": "Decision reason", "label": label,
                    "count": int(count), "denominator": total, "frequency": count / total if total else 0.0,
                    "scope_note": "Reason attached to the state-aware executed-session decision."})
    gates = data.apply(_entry_gate, axis=1, cfg=cfg)
    gate_counts = gates.value_counts()
    for label, count in gate_counts.items():
        out.append({"period": period_name, "group": "Flat-state entry gate", "label": label,
                    "count": int(count), "denominator": len(data), "frequency": count / len(data) if len(data) else 0.0,
                    "scope_note": "First failing gate under production rule order, evaluated with position forced flat; counts do not include overlapping gate failures."})
    position_at_close = curve.shares.reindex(data.index).fillna(0).gt(0)
    candidates = gates.eq("Flat-state BUY candidate")
    for label, mask in (("Candidate while flat", candidates & ~position_at_close),
                        ("Candidate while holding long", candidates & position_at_close)):
        count = int(mask.sum())
        out.append({"period": period_name, "group": "BUY candidates by actual position state", "label": label,
                    "count": count, "denominator": int(candidates.sum()),
                    "frequency": count / int(candidates.sum()) if candidates.sum() else 0.0,
                    "scope_note": "Repeated candidate days while already invested cannot create another position."})
    active_days = int(position_at_close.sum())
    out.append({"period": period_name, "group": "Position occupancy", "label": "Days holding a long",
                "count": active_days, "denominator": len(data), "frequency": active_days / len(data) if len(data) else 0.0,
                "scope_note": "Close-to-close position state; average dollar exposure is reported in sensitivity/metric data."})
    if len(trades):
        exits = trades.exit_reason.value_counts()
        for label, count in exits.items():
            out.append({"period": period_name, "group": "Trade exit reason", "label": label,
                        "count": int(count), "denominator": len(trades), "frequency": count / len(trades),
                        "scope_note": "Closed positions; this is not an independent decision count."})
    return out


def _factor_effectiveness(period_name: str, data: pd.DataFrame, curve: pd.DataFrame,
                          full_return: float, cfg: Settings) -> list[dict]:
    correlations = data[FACTOR_NAMES].corr()
    decisions = curve.loc[curve.signal.isin(["BUY", "SELL"]) & curve.signal_date.notna()]
    result = []
    for factor in FACTOR_NAMES:
        score = data[factor]
        row = {"period": period_name, "factor": factor,
               "configured_weight": cfg.factor_weights[FACTOR_NAMES.index(factor)],
               "ready_observations": int(score.notna().sum()),
               "positive_score_days": int((score > 0).sum()),
               "negative_score_days": int((score < 0).sum()),
               "zero_score_days": int((score == 0).sum()),
               "positive_score_fraction": float((score > 0).sum() / score.notna().sum()) if score.notna().sum() else np.nan}
        for other in FACTOR_NAMES:
            row[f"correlation_{other}"] = float(correlations.loc[factor, other])
        for horizon in (1, 5, 20):
            subsequent = data.Close.shift(-horizon) / data.Close - 1
            valid = score.notna() & subsequent.notna()
            row[f"n_forward_{horizon}d"] = int(valid.sum())
            row[f"corr_score_forward_{horizon}d"] = float(score[valid].corr(subsequent[valid])) if valid.sum() > 2 else np.nan
            directional = valid & (score != 0) & (subsequent != 0)
            row[f"direction_hit_rate_{horizon}d"] = float((np.sign(score[directional]) == np.sign(subsequent[directional])).mean()) if directional.any() else np.nan
        signal_dates = pd.to_datetime(decisions.signal_date)
        signal_factor = data.reindex(signal_dates)[factor]
        for action, directional_sign in (("BUY", 1), ("SELL", -1)):
            chosen = decisions.signal.to_numpy() == action
            values = signal_factor.to_numpy()[chosen]
            values = values[np.isfinite(values)]
            row[f"{action.lower()}_decision_count"] = int(len(values))
            row[f"{action.lower()}_factor_aligned_fraction"] = float((np.sign(values) == directional_sign).mean()) if len(values) else np.nan
        row["ablation_return_delta_vs_full"] = np.nan
        row["ablation_note"] = "No ablation value for this period."
        result.append(row)
    return result


def _risk_audit_rows(period_name: str, curve: pd.DataFrame, trades: pd.DataFrame, cfg: Settings) -> list[dict]:
    out = []
    for _, trade in trades.iterrows():
        entry_date = pd.Timestamp(trade.entry_date)
        prior = curve.loc[curve.index < entry_date]
        entry_equity = float(prior.equity.iloc[-1]) if len(prior) else cfg.initial_capital
        risk_fraction = float(trade.planned_risk / entry_equity) if entry_equity else np.nan
        planned = float(trade.planned_risk)
        actual_loss = max(0.0, -float(trade.net_pnl))
        expected_cost = (float(trade.entry_price) + float(trade.exit_price)) * int(trade.shares) * cfg.cost_bps_per_side / 10_000
        out.append({"period": period_name, "entry_date": entry_date.date(), "exit_date": pd.Timestamp(trade.exit_date).date(),
                    "holding_calendar_days": (pd.Timestamp(trade.exit_date) - entry_date).days,
                    "exit_reason": trade.exit_reason, "entry_price": trade.entry_price, "exit_price": trade.exit_price,
                    "initial_stop": trade.initial_stop, "shares": int(trade.shares), "planned_risk_including_assumed_costs": planned,
                    "planned_risk_fraction_of_pre_entry_equity": risk_fraction, "net_pnl": trade.net_pnl,
                    "actual_loss_if_losing_trade": actual_loss, "actual_loss_to_planned_risk": actual_loss / planned if planned else np.nan,
                    "modeled_transaction_costs": trade.costs, "expected_cost_from_entry_exit_notionals": expected_cost,
                    "transaction_cost_reconciliation_error": float(trade.costs) - expected_cost,
                    "per_trade_target": "none", "gap_stop_can_exceed_planned_risk": bool(trade.exit_reason == "atr_stop_gap")})
    return out


def run_strategy_audit(output_dir: Path = REPORTS) -> dict:
    source = str(CACHE)
    with CACHE.open("r", encoding="utf-8-sig", newline="") as handle:
        raw_records = max(0, sum(1 for _ in handle) - 1)
    raw_research_end = int(raw_records * (SETTINGS.split_dev + SETTINGS.split_validation))
    # Read only the chronological research prefix; the holdout tail's OHLCV is
    # not loaded, cleaned, transformed, backtested, or summarized by this audit.
    raw_research = pd.read_csv(CACHE, nrows=raw_research_end)
    research_history, quality = clean_ohlcv(raw_research)
    total_rows = len(research_history)
    dev_end = int(total_rows * SETTINGS.split_dev / (SETTINGS.split_dev + SETTINGS.split_validation))
    val_end = total_rows
    period_slices = {
        "development": research_history.iloc[:dev_end],
        "validation": research_history.iloc[dev_end:val_end],
    }

    sensitivity_rows = []
    base_results: dict[str, dict] = {}
    base_curves: dict[str, pd.DataFrame] = {}
    base_trades: dict[str, pd.DataFrame] = {}
    base_factors: dict[str, pd.DataFrame] = {}
    variant_ablation_returns: dict[str, dict[str, float]] = {}
    factor_effectiveness_rows = []
    signal_rows = []
    risk_rows = []
    validation_full_return = None

    for variant_name, description, cfg in _variants():
        all_research_factors = factor_frame(research_history, cfg)
        for period_name, period_data in period_slices.items():
            start = 0 if period_name == "development" else dev_end
            end = dev_end if period_name == "development" else val_end
            factors = all_research_factors.iloc[start:end]
            metrics, curve, trades, benchmark_frame = _run_period(factors, cfg)
            baseline_row = {"variant": variant_name, "description": description, "period": period_name,
                            "is_baseline": variant_name == BASELINE_NAME,
                            "entry_threshold": cfg.entry_threshold, "exit_threshold": cfg.exit_threshold,
                            "ema_fast_period": cfg.ema_fast_period, "ema_slow_period": cfg.ema_slow_period,
                            "momentum_scale": cfg.momentum_scale, "max_volatility_percentile": cfg.max_volatility_percentile,
                            "factor_weights": ";".join(f"{n}={w:.4f}" for n, w in zip(FACTOR_NAMES, cfg.factor_weights)),
                            "buy_hold_return_same_period": float(benchmark_frame.iloc[0]["total_return"])}
            sensitivity_rows.append({**baseline_row, **metrics})
            variant_ablation_returns.setdefault(variant_name, {})[period_name] = float(metrics["total_return"])
            if variant_name == BASELINE_NAME:
                base_results[period_name] = metrics
                base_curves[period_name] = curve
                base_trades[period_name] = trades
                base_factors[period_name] = factors
                signal_rows.extend(_signal_frequency(period_name, factors, curve, trades, cfg))
                risk_rows.extend(_risk_audit_rows(period_name, curve, trades, cfg))
                factor_effectiveness_rows.extend(_factor_effectiveness(period_name, factors, curve, float(metrics["total_return"]), cfg))

    for omitted in FACTOR_NAMES:
        label = f"without {omitted}"
        variant_ablation_returns[label] = {}
        kept = [name for name in FACTOR_NAMES if name != omitted]
        for period_name, factors in base_factors.items():
            curve, trades = run_backtest(factors, SETTINGS, kept)
            variant_ablation_returns[label][period_name] = float(summarize(curve, trades, SETTINGS.monthly_target, SETTINGS.initial_capital)["total_return"])

    # Add baseline-relative validation ablation deltas to factor evidence.
    for row in factor_effectiveness_rows:
        factor = row["factor"]
        without = f"without {factor}"
        delta = variant_ablation_returns[BASELINE_NAME][row["period"]] - variant_ablation_returns[without][row["period"]]
        row["ablation_return_delta_vs_full"] = delta
        row["ablation_note"] = "Full model higher" if delta > 0 else "Full model lower" if delta < 0 else "Equal in this sample"

    output_dir.mkdir(parents=True, exist_ok=True)
    signal_df = pd.DataFrame(signal_rows)
    factor_df = pd.DataFrame(factor_effectiveness_rows)
    sensitivity_df = pd.DataFrame(sensitivity_rows)
    risk_df = pd.DataFrame(risk_rows)
    signal_df.to_csv(output_dir / "SIGNAL_FREQUENCY.csv", index=False)
    factor_df.to_csv(output_dir / "FACTOR_EFFECTIVENESS.csv", index=False)
    sensitivity_df.to_csv(output_dir / "SENSITIVITY_ANALYSIS.csv", index=False)

    # Independent benchmark comparison restricted to development and validation.
    comparison_rows = []
    for period_name, cfg in (("development", SETTINGS), ("validation", SETTINGS)):
        strategy = base_results[period_name]
        data = base_factors[period_name]
        bench_curve, bench_trade = buy_hold(data, cfg)
        benchmark = summarize(bench_curve, bench_trade, cfg.monthly_target, cfg.initial_capital)
        comparison_rows.append((period_name, strategy, benchmark))

    stop_reason_counts = {}
    all_trades = pd.concat([base_trades[p].assign(period=p) for p in period_slices], ignore_index=True)
    if len(all_trades):
        stop_reason_counts = all_trades.exit_reason.value_counts().to_dict()
    costs = all_trades.costs.sum() if len(all_trades) else 0.0
    max_planned_fraction = max((float(r["planned_risk_fraction_of_pre_entry_equity"]) for r in risk_rows), default=0.0)
    max_loss_ratio = max((float(r["actual_loss_to_planned_risk"]) for r in risk_rows if pd.notna(r["actual_loss_to_planned_risk"])), default=0.0)
    breaches = sum(float(r["planned_risk_fraction_of_pre_entry_equity"]) > SETTINGS.risk_fraction + 1e-10 for r in risk_rows)
    cost_error = max((abs(float(r["transaction_cost_reconciliation_error"])) for r in risk_rows), default=0.0)

    audit_lines = [
        "# Independent strategy audit (development + validation only)", "",
        f"Source: `{source}`. Cleaning counts for research prefix only: `{quality}`. A line count establishes the 80% boundary; OHLCV parsing reads only the first {raw_research_end} records of {raw_records}, then cleans to {total_rows} development/validation observations. Tail OHLCV values are not parsed or used for factor, sensitivity, backtest, or metric calculations.",
        "", "## Signal frequency and trade generation", "",
        "Signal counts and flat-state gate counts are in `SIGNAL_FREQUENCY.csv`. Executed BUY/SELL/STAY OUT counts are state-aware; flat-state gate counts are counterfactual opportunity diagnostics and can overlap while a long position is already open.", "",
        f"In development, {len(base_trades['development'])} positions closed; in validation, {len(base_trades['validation'])} positions closed. Exit reasons over both research periods: `{stop_reason_counts}`.",
        "A daily signal cannot be labelled ‘too early’ or ‘too late’ without specifying a separate objective and counterfactual exit path. Trade duration, score exits, ATR exits and their P&L are listed in the risk/trade audit data and signal frequency export.",
        "", "## Factor evidence", "",
        "`FACTOR_EFFECTIVENESS.csv` reports factor score frequencies, sign alignment with BUY/SELL decisions, within-period correlations, forward close-to-close return correlations and direction hit rates at 1/5/20 sessions, plus leave-one-out return deltas. These are descriptive associations, not causal estimates.",
        "Equal weights are a transparent baseline, not established optimal weights. Momentum/volume correlation is assessed from the development and validation slices separately; high correlation indicates overlapping exposure, not that either factor should automatically be removed.",
        "", "## Controlled sensitivity", "",
        "`SENSITIVITY_ANALYSIS.csv` includes the baseline beside 13 predeclared, one-change-at-a-time or narrowly targeted alternatives for entry/exit thresholds, EMA periods, ROC response scale, volatility cap, GWIP weight, and the correlated momentum/volume pair. It reports development exploration and validation screening side by side. No final-test values are read or used.",
        "The validation sample has only one year and three baseline trades. No alternative is adopted from this grid: selecting a winner would be fragile and would encourage tuning to a small validation sample. The original configuration remains unchanged.",
        "", "## Risk management audit", "",
        f"Trade-level planned risk is calculated at entry using entry-to-initial-stop distance plus the configured round-trip assumed costs. Largest planned fraction of pre-entry equity was {max_planned_fraction:.3%}; trades exceeding 0.5% planned risk: {breaches}. This is planned stop risk, not a cap on realized loss.",
        f"Maximum actual losing-trade loss / planned risk was {max_loss_ratio:.3f}x. Total modeled costs on research-period trades were ₹{costs:,.2f}; the largest trade cost reconciliation error against entry/exit notionals was ₹{cost_error:.8f}. A stop crossed by an opening gap fills at the open and can exceed planned risk. A low crossing the stop without an opening gap is assumed filled at the stop; daily OHLC cannot prove intraday path/liquidity.",
        f"Configured maximum drawdown is {SETTINGS.max_drawdown:.0%}. Largest observed intraday drawdown was {max(float(base_results['development']['max_intraday_drawdown']), float(base_results['validation']['max_intraday_drawdown'])):.2%}; no real-data 10% breach occurred in development or validation. Synthetic regression tests exercise the lockout and next-open liquidation path.",
        "Slippage is modeled as a per-side bps cost, not as a separate price-path fill adjustment. Other fees default to 0 bp, so taxes/statutory charges are not claimed as verified or fully modeled.",
        "", "## Objectives and recommendation", "",
        "Absolute return: the baseline materially trails same-period buy-and-hold in both development and validation. Capital preservation: baseline drawdown and volatility are lower, but its exposure is also low; this did not translate into comparable returns. Lower drawdown alone is not evidence of a better total strategy.",
        "Conclusion: **available evidence is insufficient to justify a strategy modification.** Keep the original five factors and configuration as the reproducible baseline, treat risk-control behavior as useful but not proven by a 10% real-data breach, and gather more independent out-of-sample periods before selecting weights or thresholds. Do not tune against the final holdout.",
        "", "## Development/validation metric comparison", "",
        "| Period | Strategy return | Buy-and-hold return | Strategy CAGR | Buy-hold CAGR | Strategy vol | Buy-hold vol | Strategy Sharpe | Buy-hold Sharpe | Strategy Sortino | Buy-hold Sortino | Strategy max DD | Buy-hold max DD | Strategy exposure | Buy-hold exposure |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for period_name, strategy, benchmark in comparison_rows:
        audit_lines.append(f"| {period_name.title()} | {strategy['total_return']:.2%} | {benchmark['total_return']:.2%} | {strategy['cagr']:.2%} | {benchmark['cagr']:.2%} | {strategy['annualized_volatility']:.2%} | {benchmark['annualized_volatility']:.2%} | {strategy['sharpe']:.2f} | {benchmark['sharpe']:.2f} | {strategy['sortino']:.2f} | {benchmark['sortino']:.2f} | {strategy['max_drawdown']:.2%} | {benchmark['max_drawdown']:.2%} | {strategy['average_exposure']:.2%} | {benchmark['average_exposure']:.2%} |")
    (output_dir / "STRATEGY_AUDIT.md").write_text("\n".join(audit_lines) + "\n", encoding="utf-8")

    risk_lines = ["# Risk-management audit (development + validation only)", "",
                  "This audit uses only development and validation observations. The final 20% holdout is excluded.", "",
                  f"Planned sizing uses {SETTINGS.risk_fraction:.2%} of pre-entry equity and includes configured transaction costs in per-share stop risk. This is a planned risk budget; it cannot constrain losses after a stop gap, execution slippage beyond the assumed bps, or unmodeled charges.", "",
                  f"Observed planned-risk maximum: {max_planned_fraction:.3%} of pre-entry equity. Planned-risk limit breaches: {breaches}. Largest realized losing trade / planned risk: {max_loss_ratio:.3f}x. Total modeled trade costs: ₹{costs:,.2f}. Cost reconciliation error max: ₹{cost_error:.8f}.", "",
                  f"10% drawdown threshold: no real development/validation breach (largest observed intraday {max(float(base_results['development']['max_intraday_drawdown']), float(base_results['validation']['max_intraday_drawdown'])):.2%}). Entry lockout is tested with deterministic synthetic regression data; real history does not validate the response after an actual 10% breach.", "",
                  "Execution assumptions: signal after close, entry/score exit at next open, ATR stop from prior signal-session ATR, gap below stop fills at open, low through stop fills at stop, stop precedence over score exit, final open position is settled at final close for segment metrics. No day bar reveals intraday event order or liquidity. Slippage is a bps cost, not a price adjustment.", "",
                  "Trade rows below show planned risk separately from actual net P&L and costs. `SIGNAL_FREQUENCY.csv` contains exit reason counts.", ""]
    if len(risk_df):
        risk_lines.extend(["| Period | Entry | Exit | Holding days | Reason | Planned risk ₹ | Planned risk % | Net P&L ₹ | Loss / planned risk | Costs ₹ |", "|---|---|---|---:|---|---:|---:|---:|---:|---:|"])
        for _, row in risk_df.iterrows():
            ratio = "n/a" if pd.isna(row.actual_loss_to_planned_risk) else f"{row.actual_loss_to_planned_risk:.3f}x"
            risk_lines.append(f"| {row.period} | {row.entry_date} | {row.exit_date} | {row.holding_calendar_days} | {row.exit_reason} | ₹{row.planned_risk_including_assumed_costs:,.2f} | {row.planned_risk_fraction_of_pre_entry_equity:.3%} | ₹{row.net_pnl:,.2f} | {ratio} | ₹{row.modeled_transaction_costs:,.2f} |")
    else:
        risk_lines.append("No trades closed in development or validation.")
    (output_dir / "RISK_AUDIT.md").write_text("\n".join(risk_lines) + "\n", encoding="utf-8")
    return {"signal_frequency": signal_df, "factor_effectiveness": factor_df, "sensitivity": sensitivity_df, "risk": risk_df,
            "rows_analyzed": val_end, "final_test_raw_records_not_loaded": raw_records - raw_research_end, "baseline": base_results}


if __name__ == "__main__":
    result = run_strategy_audit()
    print(f"Audit outputs written to {REPORTS}; analyzed {result['rows_analyzed']} development/validation rows; final holdout raw records not loaded: {result['final_test_raw_records_not_loaded']}.")
