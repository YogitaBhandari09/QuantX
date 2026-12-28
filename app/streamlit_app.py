from __future__ import annotations

import html
import os
import sys
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quantatrade.config import SETTINGS
from quantatrade.data_loader import CACHE, ensure_dataset, load_data
from quantatrade.data_diagnostics import zero_volume_flat_diagnostics
from quantatrade.factors import factor_frame, factor_explanations, FACTOR_NAMES
from quantatrade.decision_engine import decision_snapshot, decide
from quantatrade.evaluation import evaluate
from scripts.gwip_study import FINAL_TEST_START_FROM_METADATA, available_explorer_dates, load_permitted_data


st.set_page_config(page_title="QuantX | 5-Factor Research Terminal", layout="wide")

NAVY = "#0F2942"
SLATE = "#64748B"
EMERALD = "#16A34A"
CORAL = "#DC2626"
AMBER = "#D97706"
FACTOR_LABELS = {
    "trend": "Trend",
    "momentum": "Momentum",
    "volume_accumulation": "Volume accumulation",
    "volatility_regime": "Volatility regime",
    "gap_pressure": "GWIP",
}
METRIC_LABELS = {
    "total_return": "Total return",
    "cagr": "CAGR",
    "win_rate": "Win rate",
    "trade_count": "Trade count",
    "avg_winner": "Average winner",
    "avg_loser": "Average loser",
    "profit_factor": "Profit factor",
    "max_drawdown": "Maximum drawdown",
    "max_intraday_drawdown": "Maximum intraday drawdown",
    "sharpe": "Sharpe ratio",
    "sortino": "Sortino ratio",
    "annualized_volatility": "Annualized volatility",
    "average_holding_days": "Average holding (days)",
    "average_trade_pnl": "Average trade P&L",
    "average_exposure": "Average exposure",
    "total_costs": "Transaction costs",
    "months_meeting_target": "Months meeting reporting benchmark",
    "months_reported": "Months reported",
}


st.markdown(
    """
    <style>
      .block-container {max-width: 1480px; padding-top: 2.35rem; padding-bottom: 2.5rem;}
      h1, h2, h3 {color: #0F2942; letter-spacing: -0.02em;}
      h1 {line-height: 1.25; margin-top: .1rem; margin-bottom: .45rem;}
      div[data-testid="stCaptionContainer"] p {color: #475569;}
      section[data-testid="stSidebar"] div[data-testid="stCaptionContainer"] p {color: #334155;}
      div[data-testid="stMetric"] {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
        padding: 0.75rem 0.9rem; box-shadow: 0 1px 2px rgba(15,41,66,0.04);
      }
      div[data-testid="stMetricLabel"] {color: #64748B;}
      div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #0F2942; border-bottom-color: #2563EB; font-weight: 650;
      }
      .qx-brand {font-size: 1.75rem; line-height: 1.2; font-weight: 750; color: #0F2942;}
      .qx-kicker {color: #475569; margin-top: .2rem; font-size: .95rem;}
      .qx-banner {
        border: 1px solid rgba(15,41,66,.08); border-left: 6px solid var(--qx-color);
        background: #FFFFFF; border-radius: 12px; padding: .8rem 1rem;
        margin: .55rem 0 .8rem; box-shadow: 0 1px 2px rgba(15,41,66,.05);
      }
      .qx-banner-top {display:flex; align-items:center; gap:.65rem; flex-wrap:wrap;}
      .qx-badge {background:var(--qx-color); color:#FFFFFF; border-radius:999px;
        padding:.28rem .7rem; font-size:.82rem; letter-spacing:.03em; font-weight:750;}
      .qx-reason {color:#1E293B; font-size:.96rem;}
      .qx-small {color:#64748B; font-size:.82rem; margin-top:.35rem;}
      .qx-sidebar-badge {display:block;text-align:center;border:1px solid #CBD5E1;
        background:#EEF2F7;color:#334155;border-radius:8px;padding:.38rem .45rem;
        font-size:.72rem;font-weight:750;letter-spacing:.07em;margin:.55rem 0 1rem;}
      div[data-testid="stExpander"] {border-color:#E2E8F0; border-radius:10px;}
      @media(max-width: 760px) {
        .block-container {padding-left:1rem;padding-right:1rem;padding-top:1.75rem;}
        .qx-brand {font-size:1.45rem;}
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_dashboard_data(source_path: str, source_mtime_ns: int):
    """Cache the existing dashboard input until the local source changes."""
    del source_mtime_ns
    return load_data(source_path)


@st.cache_data(show_spinner=False)
def cached_factor_frame(data: pd.DataFrame) -> pd.DataFrame:
    return factor_frame(data)


@st.cache_data(show_spinner=False)
def cached_evaluation(factors: pd.DataFrame):
    return evaluate(factors)


@st.cache_data(show_spinner=False)
def cached_anomaly_diagnostics(raw_source: pd.DataFrame):
    return zero_volume_flat_diagnostics(raw_source)


try:
    if not CACHE.is_file():
        dataset_url = os.environ.get("QUANTX_DATA_URL")
        if not dataset_url:
            try:
                dataset_url = st.secrets.get("QUANTX_DATA_URL")
            except Exception:
                dataset_url = None
        ensure_dataset(CACHE, url=dataset_url)
    source_mtime_ns = CACHE.stat().st_mtime_ns if CACHE.exists() else 0
    raw, counts, source = load_dashboard_data(str(CACHE), source_mtime_ns)
except Exception as exc:
    st.title("QuantX | 5-Factor Research Terminal")
    st.error(
        "The pinned RELIANCE.NS dataset is unavailable. Add the historical CSV at "
        "`data/raw/RELIANCE_NS.csv` or set `QUANTX_DATA_URL` in the environment or "
        "Streamlit secrets. The app does not fall back to downloading newer Yahoo data. "
        "Details: " + str(exc)
    )
    st.stop()

source_path = Path(source).resolve()
raw_source = pd.read_csv(source)
anomaly_diagnostics = cached_anomaly_diagnostics(raw_source)
factors = cached_factor_frame(raw)
results, curve, trades = cached_evaluation(factors)
latest = factors.iloc[-1]
summary = results["splits"]["final_test"]
backtest_position = bool(curve.shares.iloc[-1])
decision_view = decision_snapshot(
    latest,
    float(curve.equity.iloc[-1]),
    float(curve.cash.iloc[-1]),
    float(curve.peak_equity.iloc[-1]),
    in_position=backtest_position,
    current_shares=int(curve.shares.iloc[-1]),
    risk_locked=bool(curve.risk_locked.iloc[-1]),
)
action = decision_view["action"]
rationale = decision_view["reason"]
benchmark_curve = results["benchmark_curve"]
monthly_return = curve.equity.resample(pd.offsets.MonthEnd()).last().pct_change().dropna()


def decision_banner(label: str, reason: str) -> None:
    color = {"BUY": EMERALD, "SELL": CORAL, "STAY OUT": AMBER}.get(label, SLATE)
    safe_reason = html.escape(reason)
    st.markdown(
        f'<div class="qx-banner" style="--qx-color:{color}" role="status">'
        f'<div class="qx-banner-top"><span class="qx-badge">{html.escape(label)}</span>'
        f'<span class="qx-reason">{safe_reason}</span></div></div>',
        unsafe_allow_html=True,
    )


def format_metric(value: object, key: str) -> str:
    if pd.isna(value):
        return "—"
    number = float(value)
    if np.isinf(number):
        return "∞" if number > 0 else "−∞"
    if key in {
        "total_return", "cagr", "win_rate", "max_drawdown", "max_intraday_drawdown",
        "annualized_volatility", "average_exposure",
    }:
        return f"{number:+.2%}" if key in {"total_return", "cagr", "max_drawdown", "max_intraday_drawdown"} else f"{number:.2%}"
    if key in {"avg_winner", "avg_loser", "average_trade_pnl", "total_costs"}:
        return f"₹{number:,.0f}"
    if key in {"trade_count", "months_meeting_target", "months_reported"}:
        return f"{int(number):,}"
    if key == "average_holding_days":
        return f"{number:.1f} days"
    return f"{number:.2f}"


def display_metric_table(values: dict[str, dict]) -> pd.DataFrame:
    order = [key for key in METRIC_LABELS if any(key in item for item in values.values())]
    rows = []
    for key in order:
        rows.append(
            {
                "Metric": METRIC_LABELS[key],
                **{name.replace("_", " ").title(): format_metric(item.get(key), key) for name, item in values.items()},
            }
        )
    return pd.DataFrame(rows)


def format_research_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Format a display copy; preserve source values and units in results."""
    display = frame.copy()
    percent_fields = {
        "Total return", "CAGR", "Win rate", "Maximum drawdown", "Maximum intraday drawdown",
        "Annualized volatility", "Average exposure",
    }
    currency_fields = {"Average winner", "Average loser", "Average trade P&L", "Transaction costs"}
    for field in percent_fields & set(display.columns):
        if field in {"Total return", "CAGR", "Maximum drawdown", "Maximum intraday drawdown"}:
            display[field] = display[field].map(
                lambda value: "—" if pd.isna(value) else f"{float(value):+.2%}"
            )
        else:
            display[field] = display[field].map(
                lambda value: "—" if pd.isna(value) else f"{float(value):.2%}"
            )
    for field in currency_fields & set(display.columns):
        display[field] = display[field].map(
            lambda value: "—" if pd.isna(value) else f"₹{float(value):,.0f}"
        )
    for field in {"Profit factor", "Sharpe ratio", "Sortino ratio"} & set(display.columns):
        display[field] = display[field].map(
            lambda value: "—" if pd.isna(value) else ("∞" if np.isposinf(value) else f"{float(value):.2f}")
        )
    return display


def factor_chart_values() -> tuple[list[str], list[float]]:
    return (
        [FACTOR_LABELS[name] for name in FACTOR_NAMES],
        [float(latest[name]) for name in FACTOR_NAMES],
    )


@st.cache_data(show_spinner=False)
def load_explorer_factor_frame(source_path: str, source_mtime_ns: int) -> pd.DataFrame:
    """Cache factors built from the bounded Development + Validation prefix only."""
    # These arguments form the cache key so replacing the local source refreshes
    # the explorer. The loader deliberately reads at most its approved raw prefix.
    del source_path, source_mtime_ns
    permitted, _, _, _ = load_permitted_data()
    explorer = factor_frame(permitted)
    if explorer.index.max() >= FINAL_TEST_START_FROM_METADATA:
        raise AssertionError("Historical Date Explorer crossed the final-test boundary")
    return explorer


factor_labels, factor_values = factor_chart_values()
factor_colors = [EMERALD if value >= 0 else CORAL for value in factor_values]
factor_scores_chart = go.Figure(
    go.Bar(
        x=factor_values,
        y=factor_labels,
        orientation="h",
        marker_color=factor_colors,
        customdata=factor_values,
        hovertemplate="%{y}<br>Score: %{customdata:+.3f}<extra></extra>",
    )
)
factor_scores_chart.update_layout(
    title="Normalized factor scores",
    height=350,
    margin=dict(l=8, r=14, t=52, b=38),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    xaxis=dict(title="Score", range=[-1.05, 1.05], zeroline=True, zerolinecolor="#94A3B8", gridcolor="#E8EDF3"),
    yaxis=dict(autorange="reversed"),
    showlegend=False,
)

correlation = results["correlation"]
correlation_labels = [FACTOR_LABELS.get(str(name), str(name)) for name in correlation.columns]
correlation_chart = go.Figure(
    go.Heatmap(
        z=correlation.to_numpy(dtype=float),
        x=correlation_labels,
        y=[FACTOR_LABELS.get(str(name), str(name)) for name in correlation.index],
        zmin=-1,
        zmax=1,
        zmid=0,
        colorscale=[[0, CORAL], [0.5, "#F8FAFC"], [1, EMERALD]],
        text=correlation.round(2).astype(str).to_numpy(),
        texttemplate="%{text}",
        colorbar=dict(title="Correlation", tickformat=".1f"),
        hovertemplate="%{y} × %{x}<br>Correlation: %{z:.2f}<extra></extra>",
    )
)
correlation_chart.update_layout(
    title="Development factor correlation",
    height=350,
    margin=dict(l=8, r=18, t=52, b=92),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    xaxis=dict(tickangle=-28),
)

equity_chart = go.Figure()
equity_chart.add_trace(
    go.Scatter(
        x=curve.index,
        y=curve["equity"],
        mode="lines",
        name="QuantX",
        line=dict(color=NAVY, width=2.4),
        hovertemplate="%{x|%d %b %Y}<br>QuantX: ₹%{y:,.0f}<extra></extra>",
    )
)
equity_chart.add_trace(
    go.Scatter(
        x=benchmark_curve.index,
        y=benchmark_curve["equity"],
        mode="lines",
        name="Buy-and-hold",
        line=dict(color=SLATE, width=1.8, dash="dash"),
        hovertemplate="%{x|%d %b %Y}<br>Buy-and-hold: ₹%{y:,.0f}<extra></extra>",
    )
)
equity_chart.update_layout(
    title="Final-test equity curve",
    height=390,
    hovermode="x unified",
    margin=dict(l=20, r=18, t=56, b=42),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    xaxis=dict(title="Date", gridcolor="#E8EDF3"),
    yaxis=dict(title="Portfolio equity (INR)", tickprefix="₹", separatethousands=True, tickformat=",.0f", gridcolor="#E8EDF3"),
)

drawdown_chart = go.Figure()
drawdown_chart.add_trace(
    go.Scatter(
        x=curve.index,
        y=curve["drawdown"],
        mode="lines",
        name="QuantX drawdown",
        line=dict(color=CORAL, width=1.8),
        fill="tozeroy",
        fillcolor="rgba(220,38,38,0.12)",
        hovertemplate="%{x|%d %b %Y}<br>Drawdown: %{y:.2%}<extra></extra>",
    )
)
threshold_value = -SETTINGS.max_drawdown
drawdown_chart.add_trace(
    go.Scatter(
        x=[curve.index[0], curve.index[-1]],
        y=[threshold_value, threshold_value],
        mode="lines",
        name="Portfolio drawdown lockout threshold",
        line=dict(color=SLATE, width=1.4, dash="dash"),
        hovertemplate="Portfolio drawdown lockout threshold: %{y:.0%}<extra></extra>",
    )
)
drawdown_chart.update_layout(
    title="Final-test drawdown",
    height=390,
    hovermode="x unified",
    margin=dict(l=20, r=18, t=56, b=42),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    xaxis=dict(title="Date", gridcolor="#E8EDF3"),
    yaxis=dict(title="Drawdown", tickformat=".0%", gridcolor="#E8EDF3"),
)

monthly_chart = go.Figure(
    go.Bar(
        x=monthly_return.index,
        y=monthly_return.to_numpy(dtype=float),
        marker_color=[EMERALD if value >= 0 else CORAL for value in monthly_return.to_numpy(dtype=float)],
        customdata=monthly_return.to_numpy(dtype=float),
        hovertemplate="%{x|%b %Y}<br>Return: %{customdata:+.2%}<extra></extra>",
    )
)
monthly_chart.update_layout(
    title="Final-test monthly returns",
    height=300,
    margin=dict(l=18, r=18, t=52, b=42),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    xaxis=dict(title="Month", gridcolor="#E8EDF3"),
    yaxis=dict(title="Monthly return", tickformat=".0%", gridcolor="#E8EDF3"),
)


with st.sidebar:
    st.markdown('<div class="qx-brand">QuantX</div>', unsafe_allow_html=True)
    st.markdown('<div class="qx-kicker">5-Factor Research Terminal</div>', unsafe_allow_html=True)
    st.markdown("**RELIANCE.NS** · NSE India")
    st.markdown('<div class="qx-sidebar-badge">HISTORICAL SIMULATION ONLY</div>', unsafe_allow_html=True)
    st.markdown("#### Strategy & risk")
    st.caption(f"Planned risk per trade · {SETTINGS.risk_fraction:.1%}")
    st.caption(f"Initial stop distance · {SETTINGS.stop_atr_multiple:g}× ATR({SETTINGS.atr_period})")
    st.caption(f"Maximum drawdown lockout · {SETTINGS.max_drawdown:.0%}")
    st.caption(f"Monthly reporting benchmark · {SETTINGS.monthly_target:.0%}")
    st.caption("Reporting reference only; not a guaranteed return or per-trade take-profit.")
    st.markdown("#### Five-factor legend")
    st.caption(f"Trend · EMA {SETTINGS.ema_fast_period}/{SETTINGS.ema_slow_period}")
    st.caption(f"Momentum · {SETTINGS.momentum_period}-day ROC")
    st.caption(f"Volume · {SETTINGS.volume_period}-day OBV")
    st.caption(f"Volatility · ATR({SETTINGS.atr_period})")
    st.caption("Original factor · GWIP")

st.title("QuantX")
st.markdown('<div class="qx-kicker">5-Factor Research Terminal · Daily decision support for RELIANCE.NS · NSE India</div>', unsafe_allow_html=True)
st.caption("Historical simulation only · latest available-data decision is not a live quote or brokerage instruction")

overview, analysis, decisions, performance, risk, research, history = st.tabs(
    ["Overview", "Factor Analysis", "Trading Decisions", "Backtest Performance", "Risk Dashboard", "Research & Validation", "Trade History"]
)

with overview:
    st.markdown("### Latest available-data decision")
    decision_banner(action, rationale)
    primary_kpis = st.columns(3)
    primary_kpis[0].metric("Latest close", f"₹{float(latest.Close):,.2f}")
    primary_kpis[1].metric("Action", action)
    primary_kpis[2].metric("Available observations", f"{len(raw):,}")
    backtest_kpis = st.columns(2)
    backtest_kpis[0].metric("Final-test simulated equity", f"₹{float(curve.equity.iloc[-1]):,.0f}")
    backtest_kpis[1].metric("Final-test maximum drawdown", f"{summary['max_drawdown']:.2%}")
    st.caption(f"Combined score: {float(latest.score):+.3f}")
    st.caption("Historical holdout backtest metrics. Not a live portfolio balance.")

    st.caption(
        f"Signal calculated after the completed close on {latest.name:%d %b %Y}. "
        f"Backtest state at the end of supplied history: "
        f"{'holding ' + str(int(curve.shares.iloc[-1])) + ' shares' if backtest_position else 'flat'}."
    )
    overview_factors = pd.DataFrame(
        {
            "Factor": [FACTOR_LABELS[name] for name in FACTOR_NAMES],
            "Score": latest[FACTOR_NAMES].astype(float).to_numpy(),
            "Equal-weight contribution": latest[FACTOR_NAMES].astype(float).to_numpy() * np.asarray(SETTINGS.factor_weights),
        }
    )
    st.dataframe(overview_factors, hide_index=True, width="stretch", column_config={
        "Score": st.column_config.NumberColumn(format="%+.3f"),
        "Equal-weight contribution": st.column_config.NumberColumn(format="%+.3f"),
    })
    if action == "BUY":
        st.info(
            f"Reference-close plan only: next open is unknown; estimated stop "
            f"₹{decision_view['estimated_stop_at_reference_close']:,.2f}, estimated size "
            f"{decision_view['estimated_quantity_at_reference_close']:,} shares, planned risk "
            f"₹{decision_view['planned_risk_at_reference_close']:,.2f}. Actual fill and risk may differ."
        )
    st.caption(
        f"Historical final-holdout performance: {summary['total_return']:+.2%}, {summary['trade_count']} trades, "
        f"{summary['win_rate']:.1%} win rate, modeled costs ₹{summary['total_costs']:,.0f}; "
        f"same-period buy-and-hold {results['buy_hold']['final_test']['total_return']:+.2%}."
    )

    with st.expander("Data provenance & anomaly audit", expanded=False):
        provider = "Yahoo Finance adjusted OHLC cache (local file)" if source_path == CACHE.resolve() else "User-supplied local OHLCV CSV"
        modified = datetime.fromtimestamp(source_path.stat().st_mtime).astimezone().isoformat(timespec="minutes")
        provenance = pd.DataFrame(
            [
                {"Item": "Source file", "Value": str(source_path)},
                {"Item": "Data source", "Value": provider},
                {"Item": "Available date range", "Value": f"{raw.index.min():%d %b %Y} – {raw.index.max():%d %b %Y}"},
                {"Item": "Raw observations", "Value": f"{len(raw_source):,}"},
                {"Item": "Retained observations", "Value": f"{len(raw):,}"},
                {"Item": "Source file modified", "Value": modified},
                {"Item": "Validation counts", "Value": "; ".join(f"{name.replace('_', ' ')}: {count}" for name, count in counts.items())},
                {"Item": "Zero-volume flat-OHLC handling", "Value": "Excluded before indicators and backtesting; no prices are filled or invented."},
            ]
        )
        st.dataframe(provenance, hide_index=True, width="stretch")
        st.caption("Excluded anomaly dates: 2025-03-18 and 2026-01-15 when present in the source. A retained placeholder would add zero OBV/GWIP movement, reduce Wilder ATR through zero true range, and affect later normalized values.")
        if anomaly_diagnostics:
            for item in anomaly_diagnostics:
                st.write(
                    f"{item['date']:%Y-%m-%d}: OBV increment {item['obv_increment']:.1f}; "
                    f"ATR before/if retained {item['atr_before']:.4f}/{item['atr_if_retained']:.4f}; "
                    f"GWIP on the flat row {item['gwip_on_row']:.6f}; following-session GWIP "
                    f"with exclusion/retention {item['following_gwip_if_excluded']:.8e}/"
                    f"{item['following_gwip_if_retained']:.8e}."
                )
        else:
            st.write("The identified zero-volume anomaly dates are not present in this source file.")
        st.caption("Yahoo Finance adjusted OHLC is third-party data, not exchange-certified. Hashes are not shown as current-run checksums.")

with analysis:
    st.subheader("Five-factor analysis")
    score_col, corr_col = st.columns(2)
    with score_col:
        st.plotly_chart(factor_scores_chart, width="stretch", config={"displaylogo": False})
    with corr_col:
        st.plotly_chart(correlation_chart, width="stretch", config={"displaylogo": False})
    with st.expander("Factor definitions and latest readings", expanded=True):
        for name, explanation in factor_explanations(latest).items():
            st.markdown(f"**{FACTOR_LABELS[name]}:** {explanation}")
    contributions = pd.DataFrame(
        {
            "Factor": factor_labels,
            "Equal-weight contribution": [value * weight for value, weight in zip(factor_values, SETTINGS.factor_weights)],
        }
    )
    st.dataframe(contributions, hide_index=True, width="stretch", column_config={
        "Equal-weight contribution": st.column_config.NumberColumn(format="%+.3f"),
    })

with decisions:
    st.subheader("Latest available-data signal")
    st.caption("Computed after the latest available historical close. This is not a live quote, order, or broker execution.")
    decision_banner(action, rationale)
    # Retained as an accessible action KPI for the existing AppTest contract.
    st.metric("Action", action)
    st.caption(f"Combined score: {float(latest.score):+.3f}")
    summary_cols = st.columns(4)
    summary_cols[0].metric("Signal date", latest.name.strftime("%d %b %Y"))
    summary_cols[1].metric("Decision threshold", f"{decision_view['decision_threshold']:+.2f}")
    summary_cols[2].metric("Current shares", f"{decision_view['current_shares']:,}")
    summary_cols[3].metric("Risk lockout", "Active" if decision_view["risk_limit_locked"] else "Not active")
    st.caption("The portfolio values below are the historical backtest's final state, not live account balances.")
    portfolio_cols = st.columns(3)
    portfolio_cols[0].metric("Backtest ending equity", f"₹{decision_view['portfolio_equity']:,.0f}")
    portfolio_cols[1].metric("Backtest available cash", f"₹{decision_view['available_cash']:,.0f}")
    portfolio_cols[2].metric("Backtest drawdown", f"{decision_view['portfolio_drawdown']:.2%}")

    score_rows = []
    readings = decision_view["factor_readings"]
    for name in FACTOR_NAMES:
        score = decision_view["factor_scores"].get(name)
        reading = readings.get(name, {})
        if name == "trend":
            details = f"EMA{SETTINGS.ema_fast_period} {reading.get('ema_fast', float('nan')):.2f} / EMA{SETTINGS.ema_slow_period} {reading.get('ema_slow', float('nan')):.2f}; ATR {reading.get('atr', float('nan')):.2f}"
        elif name == "momentum":
            details = f"{SETTINGS.momentum_period}-day ROC {reading.get('roc', float('nan')):.2%}"
        elif name == "volume_accumulation":
            details = f"OBV change {reading.get('obv_change', float('nan')):,.0f}; mean volume {reading.get('mean_volume', float('nan')):,.0f}"
        elif name == "volatility_regime":
            details = f"ATR/close {reading.get('atr_over_close', float('nan')):.2%}; percentile {reading.get('rolling_percentile', float('nan')):.1%}"
        else:
            details = f"Gap {reading.get('gap_atr', float('nan')):.2f} ATR; intraday pressure {reading.get('intraday_pressure_atr', float('nan')):+.2f} ATR"
        score_rows.append({"Factor": FACTOR_LABELS[name], "Score": score, "Latest reading": details})
    factor_detail_frame = pd.DataFrame(score_rows)
    st.dataframe(factor_detail_frame, hide_index=True, width="stretch", column_config={
        "Score": st.column_config.NumberColumn(format="%+.3f"),
    })
    if action == "BUY":
        st.info(
            f"Proposed entry: next session open (unknown). Reference close ₹{decision_view['reference_close']:,.2f}; "
            f"estimated stop ₹{decision_view['estimated_stop_at_reference_close']:,.2f}; "
            f"estimated quantity {decision_view['estimated_quantity_at_reference_close']:,} shares; "
            f"planned risk ₹{decision_view['planned_risk_at_reference_close']:,.2f}."
        )
    else:
        st.caption(decision_view["proposed_entry"])
    st.caption(
        f"Stop reference: {SETTINGS.stop_atr_multiple:g} × ATR({SETTINGS.atr_period}). "
        f"No per-trade profit target is used; the {SETTINGS.monthly_target:.0%} monthly figure is reporting-only."
    )
    st.caption(decision_view["execution_note"])
    with st.expander("Technical decision details", expanded=False):
        technical_details = pd.DataFrame(
            [
                {"Field": "Action", "Value": action},
                {"Field": "Combined score", "Value": f"{float(latest.score):+.3f}"},
                {"Field": "Decision threshold", "Value": f"{decision_view['decision_threshold']:+.2f}"},
                {"Field": "Risk lockout", "Value": "Active" if decision_view["risk_limit_locked"] else "Not active"},
                {"Field": "Execution note", "Value": decision_view["execution_note"]},
            ]
        )
        st.dataframe(technical_details, hide_index=True, width="stretch")

    st.divider()
    st.subheader("Historical Date Explorer")
    st.caption("Historical Explorer: Development + Validation only. Final holdout excluded.")
    st.caption("The selected signal uses factor values through that date's close. No subsequent open or return is used.")
    try:
        explorer_factors = load_explorer_factor_frame(
            str(source_path), source_path.stat().st_mtime_ns
        )
        available_dates = available_explorer_dates(explorer_factors)
        if not available_dates:
            st.warning("No dates have all five warmed-up factor values in the permitted period.")
        else:
            selected_date = st.selectbox(
                "Available historical signal date",
                options=available_dates,
                index=len(available_dates) - 1,
                format_func=lambda date: pd.Timestamp(date).strftime("%d %b %Y"),
                key="gwip_historical_date",
            )
            selected_row = explorer_factors.loc[selected_date]
            market_action, market_reason = decide(selected_row, in_position=False, settings=SETTINGS)
            decision_banner(market_action, market_reason)
            st.caption(
                f"Selected date: {pd.Timestamp(selected_date):%d %b %Y} · "
                "Flat-state market-rule signal. Portfolio action is unavailable because this explorer "
                "does not infer historical position or drawdown-lockout state."
            )
            explorer_factor_table = pd.DataFrame(
                {
                    "Factor": [FACTOR_LABELS[name] for name in FACTOR_NAMES],
                    "Normalized score": [float(selected_row[name]) for name in FACTOR_NAMES],
                }
            )
            st.dataframe(
                explorer_factor_table,
                hide_index=True,
                width="stretch",
                column_config={"Normalized score": st.column_config.NumberColumn(format="%+.3f")},
            )
            component_cols = st.columns(3)
            component_cols[0].metric("Raw GWIP", f"{float(selected_row['gap_pressure']):+.4f}")
            component_cols[1].metric("Gap magnitude / prior ATR", f"{float(selected_row['gap_magnitude_atr']):.4f}")
            component_cols[2].metric("Intraday pressure / prior ATR", f"{float(selected_row['intraday_pressure_atr']):+.4f}")
            with st.expander("How GWIP is formed", expanded=False):
                st.write(
                    "GWIP = tanh(gap magnitude / prior ATR) × tanh(signed open-to-close pressure / prior ATR). "
                    "The two displayed terms are multiplied after bounding; they are not additive contributions."
                )
    except (OSError, ValueError, AssertionError) as exc:
        st.error(f"Historical Date Explorer could not load its bounded Development + Validation prefix: {exc}")

with performance:
    st.subheader("Final-holdout historical simulation")
    st.caption("Simulated historical equity only · not live trading or brokerage execution")
    st.plotly_chart(equity_chart, width="stretch", config={"displaylogo": False})
    st.plotly_chart(drawdown_chart, width="stretch", config={"displaylogo": False})
    st.caption("The dashed -10% line is the configured portfolio drawdown lockout reference, not a guaranteed maximum realized loss.")
    st.plotly_chart(monthly_chart, width="stretch", config={"displaylogo": False})
    cols = st.columns(6)
    for col, key in zip(cols, ["total_return", "cagr", "win_rate", "profit_factor", "sharpe", "sortino"]):
        value = summary[key]
        col.metric(METRIC_LABELS.get(key, key.replace("_", " ").title()), f"{value:.2%}" if key in {"total_return", "cagr", "win_rate"} else f"{value:.2f}")

with risk:
    st.subheader("Portfolio risk controls")
    st.caption("Historical holdout backtest metrics. Not a live portfolio balance.")
    risk_cols = st.columns(4)
    risk_cols[0].metric("Final-test simulated equity", f"₹{curve.equity.iloc[-1]:,.0f}")
    risk_cols[1].metric("Final-test maximum drawdown", f"{summary['max_drawdown']:.2%}")
    risk_cols[2].metric("Largest intraday drawdown", f"{summary['max_intraday_drawdown']:.2%}")
    risk_cols[3].metric("Drawdown lockout", "Triggered" if curve.risk_locked.any() else "Not triggered")
    st.write(f"Cumulative realized P&L: ₹{curve.realized_pnl.iloc[-1]:,.0f} · Current unrealized P&L: ₹{curve.unrealized_pnl.iloc[-1]:,.0f}.")
    st.write(
        f"Planned risk/trade: {SETTINGS.risk_fraction:.1%} at the initial stop · "
        f"Stop: {SETTINGS.stop_atr_multiple:g} × ATR · Exposure cap: {SETTINGS.max_exposure:.0%} · "
        f"Portfolio drawdown lockout: {SETTINGS.max_drawdown:.0%}."
    )
    st.warning("A gap through a stop can make realized loss exceed planned stop risk.")

with research:
    st.subheader("Chronological split performance")
    st.dataframe(display_metric_table(results["splits"]), hide_index=True, width="stretch")
    st.subheader("Same-period buy-and-hold benchmark")
    st.dataframe(display_metric_table(results["buy_hold"]), hide_index=True, width="stretch")

    st.subheader("Validation factor ablation")
    ablation = results["ablation"].copy()
    ablation["model"] = ablation["model"].replace({
        "all five": "All five factors",
        "without trend": "Without trend",
        "without momentum": "Without momentum",
        "without volume_accumulation": "Without volume accumulation",
        "without volatility_regime": "Without volatility regime",
        "without gap_pressure": "Without GWIP",
    })
    ablation = ablation.rename(columns={key: METRIC_LABELS.get(key, key.replace("_", " ").title()) for key in ablation.columns})
    st.dataframe(format_research_table(ablation), hide_index=True, width="stretch")

    st.subheader("Validation commission sensitivity")
    sensitivity = results["sensitivity"].copy().rename(
        columns={
            "commission_bps_per_side": "Commission / side (bp)",
            "slippage_bps_per_side": "Slippage / side (bp)",
            "other_fees_bps_per_side": "Other fees / side (bp)",
            "all_in_cost_bps_per_side": "All-in / side (bp)",
            **{key: METRIC_LABELS.get(key, key.replace("_", " ").title()) for key in METRIC_LABELS},
        }
    )
    st.dataframe(format_research_table(sensitivity), hide_index=True, width="stretch")
    st.caption(f"The {SETTINGS.monthly_target:.0%} monthly return figure is a reporting benchmark only; it does not influence entries.")
    st.caption("Factor correlation uses development data. Ablation and commission sensitivity use validation data. Final-test metrics are not used for parameter selection.")

with history:
    st.subheader("Simulated historical trade records")
    st.caption("All entries and exits below are model-generated backtest fills. QuantX has no brokerage connection and records no actual executed trades.")
    st.dataframe(trades, width="stretch")
    st.download_button("Download final-test trade history CSV", trades.to_csv(index=False).encode(), "trade_history_final_test.csv", "text/csv")
    st.download_button("Download final-test decision history CSV", curve.to_csv(index_label="Date").encode(), "decision_history_final_test.csv", "text/csv")
    st.download_button("Download factor scores CSV", factors.to_csv(index_label="Date").encode(), "factor_scores.csv", "text/csv")
