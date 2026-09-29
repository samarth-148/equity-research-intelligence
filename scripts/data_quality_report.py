"""Write docs/data_quality_report.md from the live database:  python scripts/data_quality_report.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.ingestion.quality import run_checks, to_markdown  # noqa: E402

if __name__ == "__main__":
    report = run_checks()
    out = Path(__file__).resolve().parent.parent / "docs" / "data_quality_report.md"
    out.write_text(to_markdown(report), encoding="utf-8")
    print(report.to_string(index=False))
    print(f"\nWritten to {out}")
