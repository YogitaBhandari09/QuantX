from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ticker: str = "RELIANCE.NS"
    market: str = "NSE India"
    data_period: str = "5y"
    data_interval: str = "1d"
    auto_adjust: bool = True
    initial_capital: float = 1_000_000.0
    atr_period: int = 14
    ema_fast_period: int = 20
    ema_slow_period: int = 50
    momentum_period: int = 20
    momentum_scale: float = 0.10
    volume_period: int = 20
    volatility_lookback: int = 252
    volatility_min_periods: int = 60
    risk_fraction: float = 0.005
    max_exposure: float = 0.95
    max_drawdown: float = 0.10
    stop_atr_multiple: float = 2.0
    factor_weights: tuple[float, float, float, float, float] = (0.20, 0.20, 0.20, 0.20, 0.20)
    entry_threshold: float = 0.25
    exit_threshold: float = -0.10
    max_volatility_percentile: float = 0.90
    commission_bps_per_side: float = 5.0
    slippage_bps_per_side: float = 5.0
    other_fees_bps_per_side: float = 0.0
    monthly_target: float = 0.02
    split_dev: float = 0.60
    split_validation: float = 0.20

    @property
    def cost_bps_per_side(self) -> float:
        return self.commission_bps_per_side + self.slippage_bps_per_side + self.other_fees_bps_per_side


SETTINGS = Settings()
