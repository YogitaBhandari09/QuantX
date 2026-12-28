import numpy as np
import pandas as pd
import pytest
from pathlib import Path

from quantatrade.config import SETTINGS, Settings
from quantatrade.data_validation import clean_ohlcv
from quantatrade.factors import factor_frame, FACTOR_NAMES
from quantatrade.decision_engine import decide, decision_snapshot
from quantatrade.risk_manager import position_size
from quantatrade.backtester import run_backtest
from quantatrade.evaluation import chronological_split
from quantatrade.metrics import summarize
from quantatrade.evaluation import evaluate
from quantatrade.reporting import write_report
from quantatrade.data_diagnostics import zero_volume_flat_diagnostics
from quantatrade.strategy_audit import _variants, run_strategy_audit


def sample_data(n=420):
    dates = pd.bdate_range("2020-01-01", periods=n)
    close = 100 * np.exp(np.arange(n) * .0005 + .02 * np.sin(np.arange(n) / 12))
    open_ = close * (1 + .002 * np.sin(np.arange(n) / 4))
    high = np.maximum(open_, close) * 1.01
    low = np.minimum(open_, close) * .99
    return pd.DataFrame({"Date": dates, "Open": open_, "High": high, "Low": low, "Close": close, "Volume": 100_000 + (np.arange(n) % 9) * 1000})


def test_clean_duplicates_missing_and_invalid_rows():
    frame = sample_data(4)
    frame.loc[1, "Close"] = np.nan
    frame = pd.concat([frame, frame.iloc[[2]]], ignore_index=True)
    cleaned, counts = clean_ohlcv(frame)
    assert counts["duplicate_dates"] == 1
    assert counts["rows_dropped_missing"] == 1
    assert len(cleaned) == 3


def test_clean_rejects_infinite_ohlcv_values():
    frame = sample_data(4)
    frame["Volume"] = frame["Volume"].astype(float)
    frame.loc[2, "Volume"] = np.inf
    cleaned, counts = clean_ohlcv(frame)
    assert counts["rows_dropped_invalid_ohlc"] == 1
    assert pd.Timestamp(frame.loc[2, "Date"]) not in cleaned.index


def test_zero_volume_flat_bar_is_excluded_before_indicators():
    frame = sample_data(5)
    frame.loc[2, ["Open", "High", "Low", "Close"]] = frame.loc[1, "Close"]
    frame.loc[2, "Volume"] = 0
    cleaned, counts = clean_ohlcv(frame)
    assert counts["rows_dropped_zero_volume_flat"] == 1
    assert pd.Timestamp(frame.loc[2, "Date"]) not in cleaned.index


def test_known_zero_volume_anomalies_have_expected_obv_atr_and_gwip_effects():
    frame = sample_data(550)
    frame["Date"] = pd.bdate_range("2024-01-01", periods=len(frame))
    for day in ("2025-03-18", "2026-01-15"):
        i = frame.index[frame.Date == pd.Timestamp(day)][0]
        previous_close = frame.loc[i - 1, "Close"]
        frame.loc[i, ["Open", "High", "Low", "Close"]] = previous_close
        frame.loc[i, "Volume"] = 0
    diagnostics = zero_volume_flat_diagnostics(frame)
    assert len(diagnostics) == 2
    for item in diagnostics:
        assert item["obv_increment"] == 0
        assert item["atr_if_retained"] == pytest.approx(item["atr_before"] * 13 / 14)
        assert item["gwip_on_row"] == 0
    assert diagnostics[0]["following_gwip_if_excluded"] != diagnostics[0]["following_gwip_if_retained"]


def test_factors_are_bounded_and_causal():
    data = clean_ohlcv(sample_data())[0]
    factors = factor_frame(data)
    assert factors[FACTOR_NAMES].dropna().abs().le(1.000001).all().all()
    changed = data.copy()
    changed.iloc[-1, changed.columns.get_loc("Close")] *= 1.5
    changed.iloc[-1, changed.columns.get_loc("High")] *= 1.5
    recomputed = factor_frame(changed)
    pd.testing.assert_series_equal(factors.iloc[:-1].score, recomputed.iloc[:-1].score)


def test_indicator_warmup_requires_full_factor_history():
    factors = factor_frame(clean_ohlcv(sample_data(100))[0])
    assert not factors.ready.iloc[:72].any()
    assert factors.ready.iloc[72]


def test_decision_transitions_and_thresholds():
    row = pd.Series({"ready": True, "score": .3, "trend": .4, "vol_percentile": .5})
    assert decide(row, False)[0] == "BUY"
    assert decide(row, True)[0] == "STAY OUT"
    row.score = -.2
    assert decide(row, True)[0] == "SELL"
    row.score, row.vol_percentile = .4, .99
    assert decide(row, False)[0] == "STAY OUT"


def test_ablation_buy_explanation_only_claims_enabled_gates():
    row = pd.Series({"ready": True, "score": .3, "trend": -.4, "vol_percentile": .99})
    action, reason = decide(row, False, enabled_factors={"momentum", "volume_accumulation", "gap_pressure"})
    assert action == "BUY"
    assert "trend is positive" not in reason
    assert "volatility is permitted" not in reason
    assert "gates are disabled" in reason


def test_decision_snapshot_is_explicit_about_unknown_fill_and_target():
    row = pd.Series({"ready": True, "score": .3, "trend": .4, "momentum": .2, "volume_accumulation": .3,
                     "volatility_regime": .1, "gap_pressure": .2, "vol_percentile": .5, "Close": 100.0, "atr": 2.0,
                     "ema20": 101, "ema50": 100, "roc20": .03, "obv_change": 1000, "volume_mean": 10000,
                     "volatility": .02, "gap_magnitude_atr": .2, "intraday_pressure_atr": .1})
    details = decision_snapshot(row, 1_000_000, 1_000_000, 1_000_000)
    assert details["action"] == "BUY"
    assert "unknown until" in details["proposed_entry"]
    assert details["estimated_stop_at_reference_close"] == 96
    assert details["planned_risk_at_reference_close"] <= 1_000_000 * SETTINGS.risk_fraction
    assert details["profit_target"] is None
    assert details["expected_risk_reward"] is None


def test_decision_snapshot_explains_and_enforces_drawdown_lockout():
    row = pd.Series({"ready": True, "score": .8, "trend": .5, "momentum": .2, "volume_accumulation": .3,
                     "volatility_regime": .1, "gap_pressure": .2, "vol_percentile": .5, "Close": 100.0, "atr": 2.0,
                     "ema20": 101, "ema50": 100, "roc20": .03, "obv_change": 1000, "volume_mean": 10000,
                     "volatility": .02, "gap_magnitude_atr": .2, "intraday_pressure_atr": .1})
    flat = decision_snapshot(row, 1_000_000, 1_000_000, 1_100_000, risk_locked=True)
    held = decision_snapshot(row, 1_000_000, 0, 1_100_000, in_position=True, current_shares=100, risk_locked=True)
    assert flat["action"] == "STAY OUT"
    assert held["action"] == "SELL"
    assert flat["risk_limit_locked"] and held["risk_limit_locked"]
    assert "lockout is active" in flat["reason"]


def test_position_sizing_respects_risk_cash_and_exposure():
    cfg = Settings(commission_bps_per_side=0, slippage_bps_per_side=0)
    qty = position_size(1_000_000, 100_000, 100, 95, cfg)
    assert qty == 1000
    assert qty * (100 - 95) <= 1_000_000 * cfg.risk_fraction


def test_planned_risk_budget_includes_round_trip_cost_assumptions():
    cfg = Settings(commission_bps_per_side=5, slippage_bps_per_side=5, other_fees_bps_per_side=2)
    qty = position_size(1_000_000, 1_000_000, 100, 95, cfg)
    round_trip_unit_risk = 100 - 95 + (100 + 95) * cfg.cost_bps_per_side / 10_000
    assert qty * round_trip_unit_risk <= 1_000_000 * cfg.risk_fraction


def test_backtest_charges_cost_and_gap_stop():
    # Handcrafted ready signals: buy from prior close, then gap below the stop.
    idx = pd.bdate_range("2024-01-01", periods=3)
    x = pd.DataFrame({"Open": [100, 100, 80], "High": [101, 101, 82], "Low": [99, 99, 75], "Close": [100, 100, 78],
                      "atr": [2, 2, 2], "score": [.3, .3, .3], "ready": [True] * 3, "trend": [.5] * 3, "vol_percentile": [.5] * 3}, index=idx)
    x["momentum"] = x["trend"]
    cfg = Settings(commission_bps_per_side=5, slippage_bps_per_side=5)
    curve, trades = run_backtest(x, cfg)
    assert len(trades) == 1
    assert trades.iloc[0].exit_reason == "atr_stop_gap"
    assert trades.iloc[0].exit_price == 80
    assert trades.iloc[0].costs > 0


def test_drawdown_lockout_and_split_order():
    data = clean_ohlcv(sample_data())[0]
    factors = factor_frame(data)
    splits = chronological_split(factors)
    assert splits["development"].index.max() < splits["validation"].index.min()
    assert splits["validation"].index.max() < splits["final_test"].index.min()
    assert sum(map(len, splits.values())) == len(factors)


def test_drawdown_limit_blocks_future_entries():
    idx = pd.bdate_range("2024-01-01", periods=4)
    x = pd.DataFrame({"Open": [100, 100, 100, 100], "High": [101, 101, 101, 101], "Low": [99, 99, 98, 99], "Close": [100, 100, 99, 100],
                      "atr": [2] * 4, "score": [.3] * 4, "ready": [True] * 4, "trend": [.5] * 4, "vol_percentile": [.5] * 4}, index=idx)
    curve, _ = run_backtest(x, Settings(max_drawdown=.001, commission_bps_per_side=0, slippage_bps_per_side=0))
    assert curve.risk_locked.any()
    assert curve.iloc[1].shares > 0  # Lock triggers intraday; liquidation is next open.
    assert curve.iloc[2].shares == 0
    assert curve.iloc[2].signal == "SELL"
    assert "lockout is active" in curve.iloc[2].reason
    assert curve.iloc[-1].signal == "STAY OUT"


def test_full_pipeline_integration_on_synthetic_bars(tmp_path):
    bars = clean_ohlcv(sample_data(420))[0]
    factors = factor_frame(bars)
    result, curve, trades = evaluate(factors)
    assert set(result["splits"]) == {"development", "validation", "final_test"}
    assert set(result["buy_hold"]) == {"development", "validation", "final_test"}
    assert len(result["ablation"]) == 6
    assert len(result["sensitivity"]) == 3
    assert result["sensitivity"].commission_bps_per_side.tolist() == [5, 10, 20]
    assert result["sensitivity"].slippage_bps_per_side.tolist() == [5, 5, 5]
    assert result["sensitivity"].all_in_cost_bps_per_side.tolist() == [10, 15, 25]
    assert result["correlation"].shape == (5, 5)
    assert len(curve) == len(factors.iloc[int(len(factors) * .8):])
    assert np.allclose(curve.equity, SETTINGS.initial_capital + curve.realized_pnl + curve.unrealized_pnl)
    assert {"initial_stop", "planned_risk", "profit_target", "expected_risk_reward"}.issubset(trades.columns)
    assert {"signal_date", "factor_trend", "read_ema20", "read_roc20", "read_obv_change", "read_volatility_percentile",
            "read_gap_magnitude_atr", "decision_threshold", "actual_entry_price", "actual_exit_price"}.issubset(curve.columns)
    write_report(bars, {"duplicate_dates": 0}, "synthetic test fixture (not market data)", result, curve, trades, tmp_path)
    assert (tmp_path / "BACKTEST_REPORT.md").exists()
    assert (tmp_path / "monthly_profit_final_test.csv").exists()


def test_final_holdout_changes_do_not_change_validation_metrics():
    factors = factor_frame(clean_ohlcv(sample_data(420))[0])
    baseline, _, _ = evaluate(factors)
    changed = factors.copy()
    test_start = int(len(changed) * .8)
    changed.iloc[test_start:, changed.columns.get_loc("Close")] *= 1.5
    altered, _, _ = evaluate(changed)
    assert baseline["splits"]["validation"] == altered["splits"]["validation"]


def test_metric_calculation_known_values():
    capital = SETTINGS.initial_capital
    curve = pd.DataFrame({"equity": [capital, capital * 1.1, capital * .99], "exposure": [0, .5, .5]}, index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]))
    trades = pd.DataFrame({"net_pnl": [10, -11], "costs": [1, 1], "entry_date": pd.to_datetime(["2020-01-01", "2020-01-02"]), "exit_date": pd.to_datetime(["2020-01-02", "2020-01-03"])})
    result = summarize(curve, trades)
    assert result["total_return"] == pytest.approx(-.01)
    assert result["win_rate"] == .5
    assert result["max_drawdown"] == pytest.approx(-.1)
    assert result["average_trade_pnl"] == pytest.approx(-.5)
    assert result["sortino"] == pytest.approx(0.0, abs=1e-10)


def test_signal_executes_next_open():
    idx = pd.bdate_range("2024-01-01", periods=2)
    x = pd.DataFrame({"Open": [50, 80], "High": [51, 81], "Low": [49, 79], "Close": [50, 80], "atr": [2, 2], "score": [.3, .3], "ready": [True, True], "trend": [.4, .4], "vol_percentile": [.5, .5]}, index=idx)
    curve, trades = run_backtest(x, Settings(commission_bps_per_side=0, slippage_bps_per_side=0))
    assert trades.iloc[0].entry_date == idx[1]
    assert trades.iloc[0].entry_price == 80


def test_entry_day_stop_is_checked_after_open_fill():
    idx = pd.bdate_range("2024-01-01", periods=2)
    x = pd.DataFrame({"Open": [100, 100], "High": [101, 101], "Low": [99, 95], "Close": [100, 97], "atr": [2, 2], "score": [.3, .3], "ready": [True, True], "trend": [.4, .4], "vol_percentile": [.5, .5]}, index=idx)
    _, trades = run_backtest(x, Settings(commission_bps_per_side=0, slippage_bps_per_side=0))
    assert len(trades) == 1
    assert trades.iloc[0].entry_date == trades.iloc[0].exit_date == idx[1]
    assert trades.iloc[0].exit_price == 96


def test_streamlit_dashboard_executes_without_app_exception():
    from streamlit.testing.v1 import AppTest
    app_path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(app_path), default_timeout=60).run()
    assert not app.exception
    assert any(metric.label == "Action" for metric in app.metric)
    assert any("Latest available-data decision" in markdown.value for markdown in app.markdown)
    assert any("Historical final-holdout performance" in text.value for text in app.get("markdown") + app.get("caption"))


def test_sensitivity_grid_is_bounded_and_preserves_baseline():
    variants = _variants()
    assert len(variants) == 14
    assert variants[0][0] == "Baseline"
    assert variants[0][2] == SETTINGS
    assert all(abs(sum(cfg.factor_weights) - 1) < 1e-12 for _, _, cfg in variants)


def test_strategy_audit_reads_only_development_validation_prefix(tmp_path, monkeypatch):
    raw = sample_data(500)
    raw_path = tmp_path / "short_realistic_history.csv"
    raw.to_csv(raw_path, index=False)
    import quantatrade.strategy_audit as audit
    monkeypatch.setattr(audit, "CACHE", raw_path)
    result = run_strategy_audit(tmp_path / "audit")
    assert result["rows_analyzed"] == 400
    assert result["final_test_raw_records_not_loaded"] == 100
    assert set(result["baseline"]) == {"development", "validation"}
    assert len(result["sensitivity"]) == 28
