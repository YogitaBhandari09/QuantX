from __future__ import annotations

import pandas as pd

from .config import SETTINGS, Settings
from .factors import FACTOR_NAMES
from .backtester import run_backtest
from .metrics import summarize


def chronological_split(frame: pd.DataFrame, settings: Settings = SETTINGS) -> dict[str, pd.DataFrame]:
    n = len(frame)
    a = int(n * settings.split_dev)
    b = int(n * (settings.split_dev + settings.split_validation))
    return {"development": frame.iloc[:a].copy(), "validation": frame.iloc[a:b].copy(), "final_test": frame.iloc[b:].copy()}


def evaluate(frame: pd.DataFrame, settings: Settings = SETTINGS) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    splits = chronological_split(frame, settings)
    results = {}
    curves = {}
    trades = {}
    for name, part in splits.items():
        curve, trade = run_backtest(part, settings)
        results[name] = summarize(curve, trade, settings.monthly_target, settings.initial_capital)
        curves[name], trades[name] = curve, trade
    benchmark = {}
    benchmark_curves = {}
    for name, part in splits.items():
        bcurve, btrade = buy_hold(part, settings)
        benchmark[name] = summarize(bcurve, btrade, settings.monthly_target, settings.initial_capital)
        benchmark_curves[name] = bcurve
    base = splits["validation"]
    ablation = []
    for omitted in [None, *FACTOR_NAMES]:
        kept = FACTOR_NAMES if omitted is None else [name for name in FACTOR_NAMES if name != omitted]
        curve, trade = run_backtest(base, settings, kept)
        row = {"model": "all five" if omitted is None else f"without {omitted}", **summarize(curve, trade, settings.monthly_target, settings.initial_capital)}
        ablation.append(row)
    sensitivity = []
    for bps in (5, 10, 20):
        cfg = Settings(**{**settings.__dict__, "commission_bps_per_side": float(bps)})
        curve, trade = run_backtest(base, cfg)
        sensitivity.append({"commission_bps_per_side": bps, "slippage_bps_per_side": cfg.slippage_bps_per_side,
                            "other_fees_bps_per_side": cfg.other_fees_bps_per_side,
                            "all_in_cost_bps_per_side": cfg.cost_bps_per_side, **summarize(curve, trade, cfg.monthly_target, cfg.initial_capital)})
    correlation = splits["development"][FACTOR_NAMES].corr()
    return {"splits": results, "buy_hold": benchmark, "benchmark_curve": benchmark_curves["final_test"], "ablation": pd.DataFrame(ablation), "sensitivity": pd.DataFrame(sensitivity), "correlation": correlation}, curves["final_test"], trades["final_test"]


def buy_hold(frame: pd.DataFrame, settings: Settings = SETTINGS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cash-funded buy at first open, mark daily, liquidate at final close."""
    fee = settings.cost_bps_per_side / 10_000
    first_open = float(frame.iloc[0].Open)
    qty = int(settings.initial_capital // (first_open * (1 + fee)))
    entry_cost = qty * first_open * fee
    cash = settings.initial_capital - qty * first_open - entry_cost
    equity = cash + qty * frame.Close
    exit_cost = qty * float(frame.iloc[-1].Close) * fee
    equity.iloc[-1] -= exit_cost
    curve = pd.DataFrame({"equity": equity, "exposure": qty * frame.Close / equity, "drawdown": equity / equity.cummax() - 1}, index=frame.index)
    gross = qty * (float(frame.iloc[-1].Close) - first_open)
    trade = pd.DataFrame([{"entry_date": frame.index[0], "exit_date": frame.index[-1], "entry_price": first_open,
                           "exit_price": float(frame.iloc[-1].Close), "shares": qty, "gross_pnl": gross,
                           "costs": entry_cost + exit_cost, "net_pnl": gross - entry_cost - exit_cost,
                           "return": (gross - entry_cost - exit_cost) / (qty * first_open), "exit_reason": "benchmark_end"}])
    return curve, trade
