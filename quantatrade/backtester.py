from __future__ import annotations

import pandas as pd

from .config import SETTINGS, Settings
from .decision_engine import decide
from .risk_manager import position_size

FACTOR_COLUMNS = ["trend", "momentum", "volume_accumulation", "volatility_regime", "gap_pressure"]


def run_backtest(frame: pd.DataFrame, settings: Settings = SETTINGS, factor_columns: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Use after-close decisions at the next open; mark positions at close."""
    x = frame.copy()
    if factor_columns is not None:
        weights = pd.Series(settings.factor_weights, index=FACTOR_COLUMNS, dtype=float).loc[factor_columns]
        x["score"] = x[factor_columns].mul(weights, axis=1).sum(axis=1, min_count=len(factor_columns)) / weights.sum()
        x["ready"] = x[factor_columns].notna().all(axis=1)
    fee_rate = settings.cost_bps_per_side / 10_000
    cash = settings.initial_capital
    shares = 0
    entry_price = entry_date = stop_price = initial_stop = None
    entry_cost = 0.0
    realized_pnl = 0.0
    locked = False
    peak_equity = settings.initial_capital
    pending_liquidation = False
    rows: list[dict] = []
    trades: list[dict] = []

    for i, (date, bar) in enumerate(x.iterrows()):
        prior = x.iloc[i - 1] if i else None
        was_in_position = shares > 0
        signal, reason = decide(prior, was_in_position, settings, set(factor_columns) if factor_columns is not None else None) if prior is not None else ("STAY OUT", "No prior completed session.")
        if locked:
            if shares:
                signal = "SELL"
                reason = "Portfolio drawdown lockout is active; the open position is scheduled for liquidation at this session's open."
            else:
                signal = "STAY OUT"
                reason = "Portfolio drawdown lockout is active; new entries are blocked."
        open_price = float(bar.Open)
        actual_entry_price = actual_exit_price = None
        filled_quantity = 0
        planned_risk = None

        if shares and (pending_liquidation or locked):
            fill = open_price
            actual_exit_price = fill
            exit_cost = shares * fill * fee_rate
            gross = shares * (fill - entry_price)
            cash += shares * fill - exit_cost
            trade = _trade(entry_date, date, entry_price, fill, shares, gross, entry_cost + exit_cost, "drawdown_limit", initial_stop, fee_rate)
            trades.append(trade)
            realized_pnl += trade["net_pnl"]
            shares = 0
            entry_price = entry_date = stop_price = initial_stop = None
            entry_cost = 0.0
            pending_liquidation = False
        elif shares:
            stop_fill = open_price if open_price <= stop_price else (stop_price if float(bar.Low) <= stop_price else None)
            if stop_fill is not None:
                actual_exit_price = stop_fill
                exit_cost = shares * stop_fill * fee_rate
                gross = shares * (stop_fill - entry_price)
                cash += shares * stop_fill - exit_cost
                trade = _trade(entry_date, date, entry_price, stop_fill, shares, gross, entry_cost + exit_cost,
                               "atr_stop_gap" if open_price <= stop_price else "atr_stop", initial_stop, fee_rate)
                trades.append(trade)
                realized_pnl += trade["net_pnl"]
                shares = 0
                entry_price = entry_date = stop_price = initial_stop = None
                entry_cost = 0.0
            elif signal == "SELL":
                actual_exit_price = open_price
                exit_cost = shares * open_price * fee_rate
                gross = shares * (open_price - entry_price)
                cash += shares * open_price - exit_cost
                trade = _trade(entry_date, date, entry_price, open_price, shares, gross, entry_cost + exit_cost, "score_exit", initial_stop, fee_rate)
                trades.append(trade)
                realized_pnl += trade["net_pnl"]
                shares = 0
                entry_price = entry_date = stop_price = initial_stop = None
                entry_cost = 0.0

        if shares == 0 and signal == "BUY" and not locked and not pending_liquidation:
            # ATR is from the completed signal session, never this session's future range.
            signal_atr = float(prior.atr) if prior is not None else float("nan")
            new_stop = open_price - settings.stop_atr_multiple * signal_atr
            qty = position_size(cash, cash, open_price, new_stop, settings)
            if qty > 0:
                actual_entry_price = open_price
                filled_quantity = qty
                planned_risk = qty * ((open_price - new_stop) + (open_price + new_stop) * fee_rate)
                entry_cost = qty * open_price * fee_rate
                cash -= qty * open_price + entry_cost
                shares = qty
                entry_price, entry_date, stop_price, initial_stop = open_price, date, new_stop, new_stop
                # An entry at the open can hit its protective stop later the same day.
                if float(bar.Low) <= stop_price:
                    actual_exit_price = stop_price
                    exit_cost = shares * stop_price * fee_rate
                    gross = shares * (stop_price - entry_price)
                    cash += shares * stop_price - exit_cost
                    trade = _trade(entry_date, date, entry_price, stop_price, shares, gross, entry_cost + exit_cost, "atr_stop", initial_stop, fee_rate)
                    trades.append(trade)
                    realized_pnl += trade["net_pnl"]
                    shares = 0
                    entry_price = entry_date = stop_price = initial_stop = None
                    entry_cost = 0.0

        close_price = float(bar.Close)
        equity = cash + shares * close_price
        peak_equity = max(peak_equity, equity)
        drawdown = equity / peak_equity - 1 if peak_equity else 0.0
        intraday_equity = cash + shares * float(bar.Low)
        intraday_drawdown = intraday_equity / peak_equity - 1 if peak_equity else 0.0
        if min(drawdown, intraday_drawdown) <= -settings.max_drawdown:
            locked = True
            if shares:
                pending_liquidation = True
        unrealized_pnl = shares * (close_price - entry_price) - entry_cost if shares else 0.0
        rows.append({
            "date": date, "cash": cash, "shares": shares, "equity": equity,
            "realized_pnl": realized_pnl, "unrealized_pnl": unrealized_pnl,
            "drawdown": drawdown, "intraday_drawdown": intraday_drawdown, "peak_equity": peak_equity, "signal": signal, "reason": reason,
            "signal_date": prior.name if prior is not None else None,
            "signal_score": float(prior.score) if prior is not None and pd.notna(prior.get("score")) else None,
            "decision_threshold": settings.exit_threshold if was_in_position else settings.entry_threshold,
            **{f"factor_{name}": float(prior[name]) if prior is not None and pd.notna(prior.get(name)) else None for name in FACTOR_COLUMNS},
            "read_ema20": float(prior.ema20) if prior is not None and pd.notna(prior.get("ema20")) else None,
            "read_ema50": float(prior.ema50) if prior is not None and pd.notna(prior.get("ema50")) else None,
            "read_atr": float(prior.atr) if prior is not None and pd.notna(prior.get("atr")) else None,
            "read_roc20": float(prior.roc20) if prior is not None and pd.notna(prior.get("roc20")) else None,
            "read_obv_change": float(prior.obv_change) if prior is not None and pd.notna(prior.get("obv_change")) else None,
            "read_volume_mean": float(prior.volume_mean) if prior is not None and pd.notna(prior.get("volume_mean")) else None,
            "read_volatility": float(prior.volatility) if prior is not None and pd.notna(prior.get("volatility")) else None,
            "read_volatility_percentile": float(prior.vol_percentile) if prior is not None and pd.notna(prior.get("vol_percentile")) else None,
            "read_gap_magnitude_atr": float(prior.gap_magnitude_atr) if prior is not None and pd.notna(prior.get("gap_magnitude_atr")) else None,
            "read_intraday_pressure_atr": float(prior.intraday_pressure_atr) if prior is not None and pd.notna(prior.get("intraday_pressure_atr")) else None,
            "execution_open": open_price, "stop": stop_price, "profit_target": None,
            "actual_entry_price": actual_entry_price, "actual_exit_price": actual_exit_price,
            "filled_quantity": filled_quantity, "planned_risk": planned_risk,
            "expected_risk_reward": None,
            "risk_locked": locked, "exposure": shares * close_price / equity if equity else 0.0,
        })

    if shares:
        date, bar = x.index[-1], x.iloc[-1]
        fill = float(bar.Close)
        exit_cost = shares * fill * fee_rate
        gross = shares * (fill - entry_price)
        trade = _trade(entry_date, date, entry_price, fill, shares, gross, entry_cost + exit_cost, "end_of_data_close", initial_stop, fee_rate)
        trades.append(trade)
        realized_pnl += trade["net_pnl"]
        final_cash = cash + shares * fill - exit_cost
        rows[-1].update(cash=final_cash, shares=0, equity=final_cash, realized_pnl=realized_pnl,
                        unrealized_pnl=0.0, stop=None, actual_exit_price=fill, exposure=0.0)

    equity_curve = pd.DataFrame(rows).set_index("date")
    trade_columns = ["entry_date", "exit_date", "entry_price", "exit_price", "initial_stop", "profit_target",
                     "shares", "planned_risk", "expected_risk_reward", "gross_pnl", "costs", "net_pnl", "return", "exit_reason"]
    trade_frame = pd.DataFrame(trades, columns=trade_columns)
    return equity_curve, trade_frame


def _trade(entry_date, exit_date, entry_price, exit_price, shares, gross, costs, reason, initial_stop, fee_rate):
    notional = shares * entry_price
    return {"entry_date": entry_date, "exit_date": exit_date, "entry_price": entry_price, "exit_price": exit_price,
            "initial_stop": initial_stop, "profit_target": None,
            "shares": shares, "planned_risk": shares * ((entry_price - initial_stop) + (entry_price + initial_stop) * fee_rate) if initial_stop is not None else 0.0,
            "expected_risk_reward": None, "gross_pnl": gross, "costs": costs, "net_pnl": gross - costs,
            "return": (gross - costs) / notional if notional else 0.0, "exit_reason": reason}
