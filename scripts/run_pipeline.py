"""Pipeline orchestrator (cron / Task Scheduler entry point).

    python scripts/run_pipeline.py daily     # prices -> technicals -> valuation   (run every trading day)
    python scripts/run_pipeline.py full      # companies -> fundamentals -> shares -> metrics -> daily
    python scripts/run_pipeline.py init-db   # apply sql/schema.sql only

Exit code is non-zero if any step failed, so schedulers can alert.
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.database import init_schema  # noqa: E402
from src.common import configure_logging  # noqa: E402
from src.features.financial_metrics import compute_and_store_metrics  # noqa: E402
from src.features.scoring import compute_and_store_scores  # noqa: E402
from src.features.snapshot import compute_and_store_snapshot  # noqa: E402
from src.features.technicals import compute_technicals_to_table  # noqa: E402
from src.features.valuation_metrics import compute_valuation_metrics  # noqa: E402
from src.ingestion.companies import run_ingestion as ingest_companies  # noqa: E402
from src.ingestion.fundamentals import purge_empty_periods, run_fundamentals_ingestion  # noqa: E402
from src.ingestion.prices import fetch_and_store_daily_prices, purge_invalid_prices  # noqa: E402
from src.ingestion.shares import update_shares_outstanding  # noqa: E402

logger = logging.getLogger("pipeline")

DAILY = [
    ("purge invalid prices", purge_invalid_prices),
    ("daily prices", fetch_and_store_daily_prices),
    ("technical indicators", compute_technicals_to_table),
    ("valuation metrics", compute_valuation_metrics),
    ("pillar scores", compute_and_store_scores),
    ("company snapshot", compute_and_store_snapshot),
]
FULL = [
    ("companies", ingest_companies),
    ("fundamentals", run_fundamentals_ingestion),
    ("purge empty periods", purge_empty_periods),
    ("fallback share counts", update_shares_outstanding),
    ("financial metrics", compute_and_store_metrics),
] + DAILY


def run_steps(steps) -> list[str]:
    failed = []
    for name, fn in steps:
        logger.info("=== %s ===", name)
        try:
            fn()
        except Exception:
            logger.exception("Step '%s' failed", name)
            failed.append(name)
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["daily", "full", "init-db"])
    args = parser.parse_args()
    configure_logging()

    init_schema()
    if args.mode == "init-db":
        logger.info("Schema applied.")
        return 0

    failed = run_steps(DAILY if args.mode == "daily" else FULL)
    if failed:
        logger.error("Pipeline finished with failed steps: %s", ", ".join(failed))
        return 1
    logger.info("Pipeline finished successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
