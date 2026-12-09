"""集中讀取設定。其他模組一律從這裡拿設定，不要自己讀 os.environ。"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CHUNKS_DIR = DATA_DIR / "chunks"
INDEX_DIR = DATA_DIR / "index"

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")


def has_google_key() -> bool:
    return bool(GOOGLE_API_KEY)
