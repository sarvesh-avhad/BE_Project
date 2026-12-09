"""Run Chrome tests in a disposable PostgreSQL schema with the production client."""

import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from app import config

if not (root / "frontend/dist/index.html").is_file() or not (root / ".local/test-speech.wav").is_file():
    raise SystemExit("Build the frontend and create the synthetic speech fixture first.")
port = 18174
os.environ["CLASSMIND_PORT"] = str(port)
os.environ["CLASSMIND_TEST_URL"] = f"http://127.0.0.1:{port}"
os.environ["CLASSMIND_ORIGIN"] = ""
os.environ["CLASSMIND_JWT_SECRET"] = uuid.uuid4().hex + uuid.uuid4().hex
schema = "cm_browser_" + uuid.uuid4().hex
admin = create_engine(config.DATABASE_URL, hide_parameters=True)
with admin.begin() as db:
    db.execute(text(f"CREATE SCHEMA {schema}"))
try:
    config.DATABASE_URL = (
        make_url(config.DATABASE_URL)
        .update_query_dict({"options": "-csearch_path=" + schema})
        .render_as_string(hide_password=False)
    )
    command.upgrade(Config(str(root / "backend/alembic.ini")), "head")
    from app.main import app

    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, ws_max_size=32772, access_log=False)
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        for _ in range(150):
            if server.started:
                break
            if not thread.is_alive():
                raise RuntimeError("Could not start browser test server")
            time.sleep(0.1)
        if not server.started:
            raise RuntimeError("Browser test server did not become ready")
        safe_env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith("AICREDITS_") and k not in {"DATABASE_URL", "CLASSMIND_JWT_SECRET"}
        }
        result = subprocess.run(
            [shutil.which("npm.cmd" if os.name == "nt" else "npm"), "run", "e2e", "--", *sys.argv[1:]],
            cwd=root / "frontend",
            env=safe_env,
        )
    finally:
        server.should_exit = True
        thread.join()
finally:
    with admin.begin() as db:
        db.execute(text(f"DROP SCHEMA {schema} CASCADE"))
    admin.dispose()
sys.exit(result.returncode)
