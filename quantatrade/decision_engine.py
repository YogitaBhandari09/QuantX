from __future__ import annotations

import pandas as pd
from .config import SETTINGS, Settings
from .risk_manager import position_size


def decide(row: pd.Series, in_position: bool, settings: Settings = SETTINGS, enabled_factors: set[str] | None = None) -> tuple[str, str]:
    if not bool(row.get("ready", False)):
        return "STAY OUT", "Insufficient trailing history for all five factors."
    score = float(row.score)
    if in_position:
        if score <= settings.exit_threshold:
            return "SELL", f"Combined score {score:+.2f} crossed exit threshold {settings.exit_threshold:+.2f}."
        return "STAY OUT", f"Hold existing long; score {score:+.2f} has not crossed the exit threshold."
    if (enabled_factors is None or "trend" in enabled_factors) and float(row.trend) <= 0:
        return "STAY OUT", f"Trend confirmation failed (trend score {row.trend:+.2f})."
    if (enabled_factors is None or "volatility_regime" in enabled_factors) and float(row.vol_percentile) > settings.max_volatility_percentile:
        return "STAY OUT", f"Volatility filter blocked entry ({row.vol_percentile:.0%} percentile)."
    if score >= settings.entry_threshold:
        gates = []
        if enabled_factors is None or "trend" in enabled_factors:
            gates.append("trend is positive")
        if enabled_factors is None or "volatility_regime" in enabled_factors:
            gates.append("volatility is permitted")
        context = "; " + " and ".join(gates) if gates else "; trend and volatility gates are disabled in this ablation"
        return "BUY", f"Score {score:+.2f} meets {settings.entry_threshold:+.2f}{context}."
    return "STAY OUT", f"Factor agreement insufficient: score {score:+.2f} below entry threshold {settings.entry_threshold:+.2f}."


def decision_snapshot(row: pd.Series, equity: float, cash: float, peak_equity: float,
                      in_position: bool = False, current_shares: int = 0,
                      risk_locked: bool = False,
                      settings: Settings = SETTINGS) -> dict:
    """Explain current flat/holding decision without pretending next open is known."""
    risk_locked = bool(risk_locked or row.get("risk_locked", False))
    if risk_locked:
        action = "SELL" if in_position else "STAY OUT"
        reason = "Portfolio drawdown lockout is active; new entries are blocked and any open position is scheduled for liquidation at the next open."
    else:
        action, reason = decide(row, in_position, settings)
    threshold = settings.exit_threshold if in_position else settings.entry_threshold
    close_reference = float(row.Close) if pd.notna(row.get("Close")) else None
    estimated_stop = estimated_quantity = planned_risk = None
    if action == "BUY" and close_reference is not None and pd.notna(row.get("atr")):
        estimated_stop = close_reference - settings.stop_atr_multiple * float(row.atr)
        estimated_quantity = position_size(equity, cash, close_reference, estimated_stop, settings)
        fee_rate = settings.cost_bps_per_side / 10_000
        planned_risk = estimated_quantity * ((close_reference - estimated_stop) + (close_reference + estimated_stop) * fee_rate)
    factor_names = ["trend", "momentum", "volume_accumulation", "volatility_regime", "gap_pressure"]
    return {
        "action": action,
        "reason": reason,
        "combined_score": float(row.score) if pd.notna(row.get("score")) else None,
        "decision_threshold": threshold,
        "factor_scores": {name: float(row[name]) if pd.notna(row.get(name)) else None for name in factor_names},
        "factor_readings": {
            "trend": {"ema_fast": float(row.ema20), "ema_slow": float(row.ema50), "atr": float(row.atr)},
            "momentum": {"roc": float(row.roc20)},
            "volume": {"obv_change": float(row.obv_change), "mean_volume": float(row.volume_mean)},
            "volatility": {"atr_over_close": float(row.volatility), "rolling_percentile": float(row.vol_percentile)},
            "gap_pressure": {"gap_atr": float(row.gap_magnitude_atr), "intraday_pressure_atr": float(row.intraday_pressure_atr)},
        } if bool(row.get("ready", False)) else {},
        "proposed_entry": "Next session open (unknown until it trades)" if action == "BUY" else "No new entry proposed",
        "reference_close": close_reference if action == "BUY" else None,
        "estimated_stop_at_reference_close": estimated_stop,
        "estimated_quantity_at_reference_close": estimated_quantity,
        "planned_risk_at_reference_close": planned_risk,
        "profit_target": None,
        "profit_target_note": f"No per-trade target; monthly {settings.monthly_target:.1%} is reporting-only.",
        "expected_risk_reward": None,
        "risk_reward_note": "Not defined because the strategy has no per-trade profit target.",
        "portfolio_equity": equity,
        "available_cash": cash,
        "portfolio_drawdown": equity / peak_equity - 1 if peak_equity > 0 else 0.0,
        "current_shares": current_shares,
        "risk_limit_locked": risk_locked,
        "execution_note": "Displayed entry/stop/quantity are reference estimates at the latest close; actual entry and stop are set from the next open and prior ATR.",
    }
