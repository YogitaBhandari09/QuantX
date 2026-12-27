from __future__ import annotations

import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quantatrade.config import SETTINGS
from quantatrade.data_loader import load_data
from quantatrade.data_diagnostics import zero_volume_flat_diagnostics
from quantatrade.factors import factor_frame, factor_explanations, FACTOR_NAMES
from quantatrade.decision_engine import decide, decision_snapshot
from quantatrade.evaluation import evaluate
from quantatrade.metrics import summarize

st.set_page_config(page_title="QuantaTrade Research Terminal", layout="wide")
st.title("QuantaTrade | Research Terminal")
st.caption("Historical simulation only · NSE India · RELIANCE.NS · No live trading recommendation")

try:
    raw, counts, source = load_data()
except Exception as exc:
    st.error(f"No cached dataset found. Run `python -m quantatrade.cli run --download` or add a CSV at `data/raw/RELIANCE_NS.csv`. Details: {exc}")
    st.stop()

factors = factor_frame(raw)
anomaly_diagnostics = zero_volume_flat_diagnostics(pd.read_csv(source))
results, curve, trades = evaluate(factors)
latest = factors.iloc[-1]
summary = results["splits"]["final_test"]
backtest_position = bool(curve.shares.iloc[-1])
action, rationale = decide(latest, backtest_position)
summary = results["splits"]["final_test"]
decision_view = decision_snapshot(latest, float(curve.equity.iloc[-1]), float(curve.cash.iloc[-1]),
                                  float(curve.peak_equity.iloc[-1]), in_position=backtest_position,
                                  current_shares=int(curve.shares.iloc[-1]), risk_locked=bool(curve.risk_locked.iloc[-1]))
overview, analysis, decisions, performance, risk, research, history = st.tabs(["Overview", "Factor Analysis", "Trading Decisions", "Backtest Performance", "Risk Dashboard", "Research & Validation", "Trade History"])

with overview:
    st.subheader("Explainable daily decision support")
    st.write("QuantX scores five daily market factors for RELIANCE.NS, applies long-only entry and exit rules, and evaluates a historical next-open simulation. It does not place brokerage orders.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Market / product", "NSE India", "RELIANCE.NS")
    c2.metric("History", f"{raw.index.min().date()} – {raw.index.max().date()}")
    c3.metric("Valid sessions", f"{len(raw):,}")
    c4.metric("Latest completed session", str(latest.name.date()))
    st.caption(f"Source file last modified: {datetime.fromtimestamp(Path(source).stat().st_mtime).astimezone().isoformat(timespec='minutes')}")
    st.caption(f"Data policy: excluded {counts.get('rows_dropped_zero_volume_flat', 0)} zero-volume flat-OHLC bars (2025-03-18 and 2026-01-15, when present). OBV/GWIP increments would be zero; zero true range would lower Wilder ATR by 1/14. They are excluded before indicators.")
    with st.expander("Observed zero-volume row audit"):
        for item in anomaly_diagnostics:
            st.write(f"{item['date'].date()}: OBV increment {item['obv_increment']:.1f}; ATR {item['atr_before']:.4f} before the flat row, {item['atr_if_retained']:.4f} if retained; GWIP on the row {item['gwip_on_row']:.6f}. On {item['following_date'].date()}, GWIP is {item['following_gwip_if_excluded']:.8e} with exclusion vs {item['following_gwip_if_retained']:.8e} if retained.")
        if not anomaly_diagnostics:
            st.write("Neither identified anomaly date is present in this source file.")
    st.markdown("### Latest available-data decision")
    st.metric("Action", action, f"Combined score {latest.score:+.3f}")
    st.write(f"**Why:** {rationale}")
    st.caption(f"This is a rule-based signal computed after the latest available historical close ({latest.name.date()}); it is not a live quote, brokerage instruction, or executed trade. Backtest state at the end of the supplied history: {'holding ' + str(int(curve.shares.iloc[-1])) + ' shares' if backtest_position else 'flat'}.")
    overview_factors = pd.DataFrame({"Factor": [name.replace("_", " ").title() for name in FACTOR_NAMES],
                                    "Score": latest[FACTOR_NAMES].astype(float).to_numpy(),
                                    "Equal-weight contribution": latest[FACTOR_NAMES].astype(float).to_numpy() / len(FACTOR_NAMES)})
    st.dataframe(overview_factors, hide_index=True, width="stretch")
    if action == "BUY":
        st.write(f"**Reference-only plan:** next open unknown; estimated stop ₹{decision_view['estimated_stop_at_reference_close']:,.2f}; estimated size {decision_view['estimated_quantity_at_reference_close']:,} shares; planned risk ₹{decision_view['planned_risk_at_reference_close']:,.2f}. Actual fill and risk will differ.")
    st.caption(f"Portfolio values below belong to the historical backtest, not a live account. Ending equity ₹{curve.equity.iloc[-1]:,.0f}; final-test drawdown {summary['max_drawdown']:.2%}; intraday drawdown {summary['max_intraday_drawdown']:.2%}; configured planned risk {SETTINGS.risk_fraction:.2%}; maximum drawdown lockout {SETTINGS.max_drawdown:.0%}.")
    st.write(f"**Historical final-holdout performance:** strategy {summary['total_return']:.2%} return, {summary['trade_count']} trades, {summary['win_rate']:.1%} win rate, costs ₹{summary['total_costs']:,.0f}; buy-and-hold {results['buy_hold']['final_test']['total_return']:.2%} using the matching cost assumption.")
    st.caption(f"Data source: {source} · cleaned rows: {counts} · source file modified {datetime.fromtimestamp(Path(source).stat().st_mtime).astimezone().isoformat(timespec='minutes')}. Yahoo Finance adjusted OHLC is third-party data, not exchange-certified.")
with analysis:
    st.subheader("Five normalized factor scores")
    factor_scores_chart = pd.DataFrame({"factor": FACTOR_NAMES, "score": latest[FACTOR_NAMES].astype(float).to_numpy()})
    st.plotly_chart(px.bar(factor_scores_chart, x="factor", y="score", title="Normalized factor scores"), width="stretch")
    st.subheader("Equal-weight score contributions")
    contributions = pd.DataFrame({"factor": FACTOR_NAMES, "contribution": latest[FACTOR_NAMES].astype(float).to_numpy() / len(FACTOR_NAMES)})
    st.plotly_chart(px.bar(contributions, x="factor", y="contribution", title="Equal-weight contributions"), width="stretch")
    for name, explanation in factor_explanations(latest).items():
        st.write(f"**{name.replace('_', ' ').title()}:** {explanation}")
    st.subheader("Development-period factor correlation")
    st.plotly_chart(px.imshow(results["correlation"], text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1), width="stretch")
with decisions:
    st.caption("Latest available historical-data signal. It is not a live quote, order, or broker execution.")
    st.metric("Signal", action, f"Score {latest.score:+.3f}")
    st.write(f"**Signal date:** {latest.name.date()} (computed after close; any order fills at the next session open).")
    st.write(f"**Decision:** {rationale}")
    st.json(decision_view)
    st.write(f"**Stop reference:** {SETTINGS.stop_atr_multiple:g} × ATR{SETTINGS.atr_period} = ₹{SETTINGS.stop_atr_multiple * latest.atr:,.2f} from a hypothetical entry price. No per-trade profit target is used; the 2% monthly target is reporting-only.")
with performance:
    st.subheader("Final-holdout historical simulation (not live trading)")
    st.line_chart(pd.DataFrame({"Strategy": curve.equity, "Buy and hold": results["benchmark_curve"].equity}))
    st.write(f"Buy-and-hold final-test return: {results['buy_hold']['final_test']['total_return']:.2%} (same assumed per-side cost).")
    st.line_chart(curve.drawdown)
    monthly_return = curve.equity.resample(pd.offsets.MonthEnd()).last().pct_change().dropna()
    st.subheader("Final-test monthly returns")
    monthly_chart = pd.DataFrame({"month": monthly_return.index, "return": monthly_return.to_numpy()})
    st.plotly_chart(px.bar(monthly_chart, x="month", y="return", title="Monthly return"), width="stretch")
    cols = st.columns(6)
    for col, key in zip(cols, ["total_return", "cagr", "win_rate", "profit_factor", "sharpe", "sortino"]):
        value = summary[key]
        col.metric(key.replace("_", " ").title(), f"{value:.2%}" if key in {"total_return", "cagr", "win_rate"} else f"{value:.2f}")
    st.caption("The report directory includes monthly/yearly profits and costs. Benchmark comparison is displayed in Research & Validation.")
with risk:
    st.metric("Final-test ending simulated equity", f"₹{curve.equity.iloc[-1]:,.0f}")
    st.metric("Largest final-test drawdown", f"{summary['max_drawdown']:.2%}")
    st.metric("Largest intraday drawdown", f"{summary['max_intraday_drawdown']:.2%}")
    st.write(f"Cumulative realized P&L: ₹{curve.realized_pnl.iloc[-1]:,.0f} · Current unrealized P&L: ₹{curve.unrealized_pnl.iloc[-1]:,.0f}.")
    st.write(f"Risk/trade: {SETTINGS.risk_fraction:.2%} of equity at planned stop · Stop: {SETTINGS.stop_atr_multiple:g} ATR · Exposure cap: {SETTINGS.max_exposure:.0%} · Overall loss lockout: {SETTINGS.max_drawdown:.0%}.")
    st.write(f"Drawdown lockout triggered: {'Yes' if curve.risk_locked.any() else 'No'}.")
    st.warning("A gap through the stop can make realized loss exceed planned stop risk.")
with research:
    st.subheader("Split metrics")
    st.dataframe(pd.DataFrame(results["splits"]).T, width="stretch")
    st.write("Buy-and-hold benchmark (matching split and assumed costs)")
    st.dataframe(pd.DataFrame(results["buy_hold"]).T, width="stretch")
    st.subheader("Validation factor ablation")
    st.dataframe(results["ablation"], width="stretch")
    st.subheader("Validation sensitivity: commission per side plus configured slippage")
    st.dataframe(results["sensitivity"], width="stretch")
    st.write(f"Monthly {SETTINGS.monthly_target:.0%} return target is a reporting benchmark only; it does not influence entries.")
    st.caption("Correlation is calculated on development only; factor ablations and cost sensitivity use validation only. Final-test metrics are not used to choose parameters.")
with history:
    st.subheader("Simulated historical trade records")
    st.caption("All entries and exits below are model-generated backtest fills. QuantX has no brokerage connection; there are no actual executed trades in this report.")
    st.dataframe(trades, width="stretch")
    st.download_button("Download final-test trade history CSV", trades.to_csv(index=False).encode(), "trade_history_final_test.csv", "text/csv")
    st.download_button("Download final-test decision history CSV", curve.to_csv(index_label="Date").encode(), "decision_history_final_test.csv", "text/csv")
    st.download_button("Download factor scores CSV", factors.to_csv(index_label="Date").encode(), "factor_scores.csv", "text/csv")
