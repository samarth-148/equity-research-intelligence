"""Exchange rates for companies that report their accounts in a foreign currency (e.g. USD-reporting IT firms).

Statement values are converted to INR at the rate on the period-end date (last trading day on/before it). Income and
cash-flow items would ideally use the period average; using the closing rate is a documented approximation.
"""
from datetime import date, timedelta

import pandas as pd
import yfinance as yf


def fx_series(currency: str, start: date, end: date) -> pd.Series:
    """Daily <currency>->INR close rates indexed by date. Raises if none could be fetched (never guesses)."""
    pair = f"{currency}INR=X"
    data = yf.download(pair, start=(start - timedelta(days=10)).isoformat(),
                       end=(end + timedelta(days=5)).isoformat(), auto_adjust=False, progress=False)
    if data is None or data.empty:
        raise RuntimeError(f"No FX data for {pair}")
    close = data["Close"]
    close = close.iloc[:, 0] if isinstance(close, pd.DataFrame) else close
    close = close.dropna()
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    return close.sort_index()


def rate_on(series: pd.Series, when: date) -> float:
    """Last available rate on or before `when`."""
    ts = pd.Timestamp(when)
    eligible = series[series.index <= ts]
    if eligible.empty:
        raise RuntimeError(f"No FX rate on/before {when}")
    return float(eligible.iloc[-1])
