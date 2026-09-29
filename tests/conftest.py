import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Real .env wins (so integration tests can reach the DB); otherwise unit tests still import without one.
load_dotenv(ROOT / ".env")
os.environ.setdefault("DB_PASSWORD", "test-password")
