from .config import SETTINGS, Settings


def position_size(equity: float, cash: float, entry: float, stop: float, settings: Settings = SETTINGS) -> int:
    if min(equity, cash, entry, stop) <= 0 or stop >= entry:
        return 0
    risk_budget = equity * settings.risk_fraction
    fee_rate = settings.cost_bps_per_side / 10_000
    risk_per_share = (entry - stop) + (entry + stop) * fee_rate
    by_risk = int(risk_budget // risk_per_share)
    by_cash = int(cash // (entry * (1 + settings.cost_bps_per_side / 10_000)))
    by_exposure = int((equity * settings.max_exposure) // entry)
    return max(0, min(by_risk, by_cash, by_exposure))
