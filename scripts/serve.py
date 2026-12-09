"""Serve the built notebook and API on the configured loopback port."""
import os
import sys
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
load_dotenv(root / ".env")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.getenv("CLASSMIND_PORT", "8000")),
                ws_max_size=32772)
