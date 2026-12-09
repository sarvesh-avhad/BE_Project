import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL") or dotenv_values(ROOT / ".local/db.env").get("DATABASE_URL")
RATE = 16000
WINDOW = 5 * RATE
NOTE_INTERVAL = max(5, int(os.getenv("NOTE_INTERVAL_SECONDS", "25")))
