"""Small helpers shared across ingestion and feature modules."""
import logging
import math
from datetime import date, datetime

import numpy as np
import pandas as pd

from config import settings


def configure_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    )


def clean_val(val):
    """Convert NumPy/pandas scalars to plain Python; NaN/NaT/inf -> None (Postgres NUMERIC would store 'NaN')."""
    if val is None:
        return None
    if isinstance(val, (pd.Timestamp, datetime, date)):
        return None if pd.isna(val) else val
    if isinstance(val, (np.floating, float)):
        return None if (math.isnan(val) or math.isinf(val)) else float(val)
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return val


def df_to_records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> list of dicts safe to hand to SQLAlchemy (no NaN, no NumPy types)."""
    cols = list(df.columns)
    return [{c: clean_val(v) for c, v in zip(cols, row)} for row in df.itertuples(index=False, name=None)]
