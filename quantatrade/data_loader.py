from __future__ import annotations

from pathlib import Path
import pandas as pd

from .config import SETTINGS
from .data_validation import clean_ohlcv

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = RAW / "RELIANCE_NS.csv"


def load_data(path: str | Path | None = None, download: bool = False) -> tuple[pd.DataFrame, dict[str, int], str]:
    source = Path(path) if path else CACHE
    if download:
        try:
            import yfinance as yf
            RAW.mkdir(parents=True, exist_ok=True)
            downloaded = yf.download(SETTINGS.ticker, period=SETTINGS.data_period, interval=SETTINGS.data_interval,
                                     auto_adjust=SETTINGS.auto_adjust, progress=False, multi_level_index=False)
            if downloaded is None or downloaded.empty:
                raise ValueError("Yahoo Finance returned no rows")
            downloaded.to_csv(CACHE, index_label="Date")
            source = CACHE
        except Exception as exc:
            if not source.exists():
                raise RuntimeError(f"Download failed and no CSV fallback exists at {source}: {exc}") from exc
    if not source.exists():
        raise FileNotFoundError(f"No data at {source}. Use --download or provide a CSV with Date/Open/High/Low/Close/Volume.")
    frame = pd.read_csv(source)
    cleaned, counts = clean_ohlcv(frame)
    return cleaned, counts, str(source)
