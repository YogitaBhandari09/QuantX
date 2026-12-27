from __future__ import annotations

import argparse
from pathlib import Path

from .data_loader import load_data, ROOT
from .factors import factor_frame, factor_explanations
from .evaluation import evaluate
from .reporting import write_report
from .config import SETTINGS


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the QuantaTrade historical research pipeline")
    parser.add_argument("run", nargs="?", default="run")
    parser.add_argument("--download", action="store_true", help="download adjusted daily data with yfinance")
    parser.add_argument("--input", help="CSV path with Date/Open/High/Low/Close/Volume")
    args = parser.parse_args()
    data, counts, source = load_data(args.input, args.download)
    factors = factor_frame(data)
    results, final_curve, final_trades = evaluate(factors)
    write_report(data, counts, source, results, final_curve, final_trades, ROOT / "reports")
    latest = factors.iloc[-1]
    print(f"{SETTINGS.ticker} | {data.index.min().date()} through {data.index.max().date()} | source={source}")
    print(f"Latest completed-session signal: {latest.name.date()} | {latest.score:+.3f} | explanations={factor_explanations(latest)}")
    print("Split metrics:")
    for name, metrics in results["splits"].items():
        print(name, metrics)
    print(f"Reports written to {ROOT / 'reports'}")


if __name__ == "__main__":
    main()
