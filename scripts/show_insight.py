"""Print the plain-English insight for a ticker:  python scripts/show_insight.py IDEA.NS"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intelligence.insights import format_insight, get_insight  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/show_insight.py TICKER.NS")
    result = get_insight(sys.argv[1].upper())
    print(format_insight(result) if result else f"No scores found for {sys.argv[1]}. Run the pipeline first.")
