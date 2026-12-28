from __future__ import annotations

import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

import pandas as pd

from .config import SETTINGS
from .data_validation import clean_ohlcv

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = RAW / "RELIANCE_NS.csv"
EXPECTED_DATA_SHA256 = "3134AC38E9EB83FADE5A6033F3829D575F264BB78186F15CE628C5A875F39CE8"


def ensure_dataset(
    path: str | Path = CACHE,
    url: str | None = None,
    timeout: float = 30.0,
) -> Path:
    """Return the local dataset, or atomically install the pinned release copy.

    This bootstrap never calls yfinance. Existing local data always takes
    precedence; a missing file requires an explicit URL or QUANTX_DATA_URL.
    """
    destination = Path(path)
    if destination.is_file():
        return destination

    download_url = url or os.environ.get("QUANTX_DATA_URL")
    if not download_url:
        raise FileNotFoundError(
            f"Dataset is missing at {destination}. Set QUANTX_DATA_URL in the "
            "environment or Streamlit secrets to the pinned RELIANCE_NS.csv release URL."
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    digest = hashlib.sha256()
    try:
        with urlopen(download_url, timeout=timeout) as response:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=destination.parent, prefix=f".{destination.name}.",
                suffix=".download", delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                while chunk := response.read(1024 * 1024):
                    digest.update(chunk)
                    temporary_file.write(chunk)

        actual_sha256 = digest.hexdigest().upper()
        if actual_sha256 != EXPECTED_DATA_SHA256:
            raise ValueError(
                "Downloaded RELIANCE_NS.csv failed SHA-256 verification: "
                f"expected {EXPECTED_DATA_SHA256}, received {actual_sha256}."
            )

        # Another app worker may have completed the same bootstrap meanwhile.
        if destination.exists():
            temporary_path.unlink(missing_ok=True)
            return destination
        os.replace(temporary_path, destination)
        temporary_path = None
        return destination
    except Exception as exc:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        if isinstance(exc, ValueError):
            raise RuntimeError(str(exc)) from exc
        raise RuntimeError(
            f"Could not download the pinned RELIANCE_NS.csv dataset from "
            f"QUANTX_DATA_URL: {exc}"
        ) from exc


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
