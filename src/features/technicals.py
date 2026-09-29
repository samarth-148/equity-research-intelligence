"""Technical indicators (returns, SMA/EMA, RSI, MACD, volatility) computed from daily_prices."""
import logging

import numpy as np
import pandas as pd
from sqlalchemy import text

from config import settings
from config.database import engine
from src.common import configure_logging, df_to_records

logger = logging.getLogger(__name__)

INDICATOR_COLUMNS = [
    "daily_return", "sma_20", "sma_50", "sma_200", "ema_20", "ema_50", "ema_200",
    "rsi_14", "macd", "macd_signal", "volatility_30",
]

UPSERT_TECHNICALS = text("""
    INSERT INTO company_technical_indicators (
        ticker, trade_date, daily_return, sma_20, sma_50, sma_200,
        ema_20, ema_50, ema_200, rsi_14, macd, macd_signal, volatility_30
    ) VALUES (
        :ticker, :trade_date, :daily_return, :sma_20, :sma_50, :sma_200,
        :ema_20, :ema_50, :ema_200, :rsi_14, :macd, :macd_signal, :volatility_30
    )
    ON CONFLICT (ticker, trade_date) DO UPDATE SET
        daily_return = EXCLUDED.daily_return, sma_20 = EXCLUDED.sma_20, sma_50 = EXCLUDED.sma_50,
        sma_200 = EXCLUDED.sma_200, ema_20 = EXCLUDED.ema_20, ema_50 = EXCLUDED.ema_50,
        ema_200 = EXCLUDED.ema_200, rsi_14 = EXCLUDED.rsi_14, macd = EXCLUDED.macd,
        macd_signal = EXCLUDED.macd_signal, volatility_30 = EXCLUDED.volatility_30;
""")


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI (exponential smoothing, alpha=1/period). Flat-up series -> 100."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.where(~((loss == 0) & gain.notna()), 100.0)


def compute_indicators(prices: pd.DataFrame) -> pd.DataFrame:
    """prices: columns [trade_date, close_price] sorted ascending. Returns trade_date + INDICATOR_COLUMNS."""
    close = pd.to_numeric(prices["close_price"], errors="coerce")
    out = pd.DataFrame({"trade_date": prices["trade_date"].values})
    ret = close.pct_change()
    out["daily_return"] = ret.values
    for n in (20, 50, 200):
        out[f"sma_{n}"] = close.rolling(n).mean().values
        out[f"ema_{n}"] = close.ewm(span=n, adjust=False).mean().values
    out["rsi_14"] = calculate_rsi(close).values
    macd = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    out["macd"] = macd.values
    out["macd_signal"] = macd.ewm(span=9, adjust=False).mean().values
    out["volatility_30"] = (ret.rolling(30).std() * np.sqrt(252)).values
    return out[["trade_date"] + INDICATOR_COLUMNS]


REWRITE_DAYS = 7  # re-write the last week too, so a bar that was corrected after download is refreshed


def rows_to_write(ind: pd.DataFrame, last_stored) -> pd.DataFrame:
    """Indicators are computed on the FULL price history (exact EMAs) but only new rows are written."""
    if last_stored is None:
        return ind
    cutoff = pd.Timestamp(last_stored) - pd.Timedelta(days=REWRITE_DAYS)
    return ind[pd.to_datetime(ind["trade_date"]) >= cutoff]


def compute_technicals_to_table() -> None:
    with engine.connect() as conn:
        tickers = [r[0] for r in conn.execute(text("SELECT DISTINCT ticker FROM daily_prices ORDER BY 1;"))]
        last_stored = {r[0]: r[1] for r in conn.execute(
            text("SELECT ticker, MAX(trade_date) FROM company_technical_indicators GROUP BY ticker;"))}
    logger.info("Computing technical indicators for %d tickers...", len(tickers))

    failures = []
    for ticker in tickers:
        try:
            with engine.connect() as conn:
                prices = pd.read_sql(
                    text("SELECT trade_date, close_price FROM daily_prices "
                         "WHERE ticker = :t AND close_price IS NOT NULL ORDER BY trade_date;"),
                    conn, params={"t": ticker})
            if len(prices) < settings.MIN_PRICE_ROWS_FOR_TECHNICALS:
                logger.warning("Insufficient price data for %s (%d rows). Skipping.", ticker, len(prices))
                continue

            ind = rows_to_write(compute_indicators(prices), last_stored.get(ticker))
            if ind.empty:
                continue
            ind.insert(0, "ticker", ticker)
            with engine.begin() as conn:
                conn.execute(UPSERT_TECHNICALS, df_to_records(ind))
            logger.info("Technicals stored for %s (%d rows)", ticker, len(ind))
        except Exception as e:
            failures.append(ticker)
            logger.error("Error computing technicals for %s: %s", ticker, e)
    if failures:
        logger.warning("Technicals failed for %d tickers: %s", len(failures), ", ".join(failures))


if __name__ == "__main__":
    configure_logging()
    compute_technicals_to_table()
