from __future__ import annotations

import numpy as np
import pandas as pd
from .config import SETTINGS


def summarize(curve: pd.DataFrame, trades: pd.DataFrame, target: float = .02, initial_capital: float = SETTINGS.initial_capital) -> dict[str, float | int]:
    equity = curve.equity.astype(float)
    returns = equity.pct_change().dropna()
    years = max((equity.index[-1] - equity.index[0]).days / 365.25, 1 / 365.25) if len(equity) else 0
    total = equity.iloc[-1] / initial_capital - 1 if len(equity) else 0.0
    wins = trades.loc[trades.net_pnl > 0, "net_pnl"] if not trades.empty else pd.Series(dtype=float)
    losses = trades.loc[trades.net_pnl < 0, "net_pnl"] if not trades.empty else pd.Series(dtype=float)
    gross_profit = float(wins.sum())
    gross_loss = float(-losses.sum())
    monthly = equity.resample(pd.offsets.MonthEnd()).last().pct_change().dropna()
    downside_deviation = float(np.sqrt(np.square(returns.clip(upper=0)).mean())) if len(returns) else 0.0
    peak = equity.cummax()
    return {"total_return": total, "cagr": (equity.iloc[-1] / initial_capital) ** (1 / years) - 1 if len(equity) and equity.iloc[-1] > 0 else -1.0,
            "win_rate": len(wins) / len(trades) if len(trades) else 0.0, "trade_count": int(len(trades)),
            "avg_winner": float(wins.mean()) if len(wins) else 0.0, "avg_loser": float(losses.mean()) if len(losses) else 0.0,
            "profit_factor": gross_profit / gross_loss if gross_loss else (float("inf") if gross_profit else 0.0),
            "max_drawdown": float((equity / peak - 1).min()) if len(equity) else 0.0,
            "max_intraday_drawdown": float(curve.intraday_drawdown.min()) if "intraday_drawdown" in curve and len(curve) else (float((equity / peak - 1).min()) if len(equity) else 0.0),
            "sharpe": float(returns.mean() / returns.std() * np.sqrt(252)) if len(returns) > 1 and returns.std() else 0.0,
            "sortino": float(returns.mean() / downside_deviation * np.sqrt(252)) if downside_deviation else 0.0,
            "annualized_volatility": float(returns.std() * np.sqrt(252)) if len(returns) > 1 else 0.0,
            "average_holding_days": float((pd.to_datetime(trades.exit_date) - pd.to_datetime(trades.entry_date)).dt.days.mean()) if len(trades) else 0.0,
            "average_trade_pnl": float(trades.net_pnl.mean()) if len(trades) else 0.0,
            "average_exposure": float(curve.exposure.mean()) if len(curve) else 0.0,
            "total_costs": float(trades.costs.sum()) if len(trades) else 0.0,
            "months_meeting_target": int((monthly >= target).sum()), "months_reported": int(len(monthly))}


def period_profit(curve: pd.DataFrame, frequency: str) -> pd.DataFrame:
    offset = pd.offsets.MonthEnd() if frequency == "M" else pd.offsets.YearEnd() if frequency == "Y" else frequency
    end_equity = curve.equity.resample(offset).last().dropna()
    return pd.DataFrame({"ending_equity": end_equity, "profit": end_equity.diff().fillna(end_equity.iloc[0] - curve.equity.iloc[0]), "return": end_equity.pct_change().fillna(end_equity.iloc[0] / curve.equity.iloc[0] - 1)})
