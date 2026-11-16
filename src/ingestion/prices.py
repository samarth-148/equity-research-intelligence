"""Incremental daily OHLCV ingestion.

All prices are stored UNADJUSTED (auto_adjust=False) so that close_price * shares_outstanding is a true market cap.
Rows without a close (e.g. a session still in progress) are dropped, never stored as NULL.
"""
import logging
from datetime import date, timedelta

import pandas as pd
import yfinance as yf
from sqlalchemy import text

from config import settings
from config.database import engine
from src.common import configure_logging, df_to_records

logger = logging.getLogger(__name__)

PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
UPSERT_PRICES = text("""
    INSERT INTO daily_prices (ticker, trade_date, open_price, high_price, low_price, close_price, volume)
    VALUES (:ticker, :trade_date, :open_price, :high_price, :low_price, :close_price, :volume)
    ON CONFLICT (ticker, trade_date) DO UPDATE SET
        open_price = EXCLUDED.open_price, high_price = EXCLUDED.high_price, low_price = EXCLUDED.low_price,
        close_price = EXCLUDED.close_price, volume = EXCLUDED.volume;
""")


def get_latest_dates() -> dict[str, date | None]:
    """ticker -> latest stored trade_date (None if the company has no prices yet)."""
    query = text("""
        SELECT c.ticker, MAX(d.trade_date) FROM companies c
        LEFT JOIN daily_prices d ON d.ticker = c.ticker
        GROUP BY c.ticker;
    """)
    with engine.connect() as conn:
        return {ticker: latest for ticker, latest in conn.execute(query)}


def parse_download(data: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    """Normalise a yf.download(group_by='ticker') frame into daily_prices rows (handles 1 or many tickers)."""
    if data is None or data.empty:
        return pd.DataFrame()

    frames = []
    for ticker in tickers:
        if isinstance(data.columns, pd.MultiIndex):
            if ticker not in data.columns.get_level_values(0):
                continue
            df = data[ticker].copy()
        else:  # single-ticker download with flat columns
            df = data.copy()

        if "Close" not in df.columns:
            continue
        df = df.dropna(subset=["Close"])
        df = df[df["Close"] > 0]
        if df.empty:
            continue
        df.index = pd.to_datetime(df.index).tz_localize(None) if getattr(df.index, "tz", None) else pd.to_datetime(df.index)
        df = df.rename_axis("trade_date").reset_index()
        df["ticker"] = ticker
        df["trade_date"] = df["trade_date"].dt.date
        df = df.rename(columns={"Open": "open_price", "High": "high_price", "Low": "low_price",
                                "Close": "close_price", "Volume": "volume"})
        for col in ("open_price", "high_price", "low_price", "close_price"):
            df[col] = df[col].round(4)
        df["volume"] = df["volume"].astype("Int64")
        frames.append(df[["ticker", "trade_date", "open_price", "high_price", "low_price", "close_price", "volume"]])

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _download(tickers: list[str], start: date) -> pd.DataFrame:
    logger.info("Downloading %d tickers from %s...", len(tickers), start)
    data = yf.download(tickers, start=start.isoformat(), group_by="ticker", auto_adjust=False,
                       progress=False, threads=True)
    return parse_download(data, tickers)


def fetch_and_store_daily_prices() -> int:
    """Per-ticker incremental load. New tickers get full history; existing tickers refetch from their last
    stored date (inclusive, so a previously partial bar is corrected). Returns rows upserted."""
    latest = get_latest_dates()
    if not latest:
        logger.warning("No companies found. Run company ingestion first.")
        return 0

    today = date.today()
    history_start = today - timedelta(days=365 * settings.PRICE_HISTORY_YEARS)
    new = [t for t, d in latest.items() if d is None]
    existing = {t: d for t, d in latest.items() if d is not None and d < today}

    frames = []
    if new:
        frames.append(_download(new, history_start))
    if existing:
        # One batched request from the oldest last-date; the upsert makes any overlap harmless.
        frames.append(_download(list(existing), min(existing.values())))

    frames = [f for f in frames if not f.empty]
    if not frames:
        logger.info("Prices already up to date.")
        return 0

    prices = pd.concat(frames, ignore_index=True).drop_duplicates(["ticker", "trade_date"], keep="last")
    records = df_to_records(prices)
    # with engine.begin() as conn:
    #     conn.execute(UPSERT_PRICES, records)

    CHUNK = 2000
    for i in range(0, len(records), CHUNK):
        with engine.begin() as conn:
         conn.execute(UPSERT_PRICES, records[i:i + CHUNK])

    logger.info("Upserted %d price rows for %d tickers.", len(records), prices["ticker"].nunique())
    return len(records)


def purge_invalid_prices() -> int:
    """Remove rows with NULL/non-positive close (leftovers from partial-session downloads). Cascades to technicals."""
    with engine.begin() as conn:
        res = conn.execute(text("DELETE FROM daily_prices WHERE close_price IS NULL OR close_price <= 0;"))
    if res.rowcount:
        logger.info("Purged %d invalid price rows.", res.rowcount)
    return res.rowcount


if __name__ == "__main__":
    configure_logging()
    purge_invalid_prices()
    fetch_and_store_daily_prices()
