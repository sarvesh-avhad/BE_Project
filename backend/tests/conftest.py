"""Run tests in a fresh, randomly named PostgreSQL schema and apply the real migration."""
import os
import sys
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app import config

schema = "classmind_test_" + uuid.uuid4().hex
os.environ["CLASSMIND_PORT"] = "8000"
os.environ["CLASSMIND_ORIGIN"] = ""
os.environ["CLASSMIND_JWT_SECRET"] = uuid.uuid4().hex + uuid.uuid4().hex
admin = create_engine(config.DATABASE_URL, hide_parameters=True)
url = make_url(config.DATABASE_URL).update_query_dict({"options": "-csearch_path=" + schema})
config.DATABASE_URL = url.render_as_string(hide_password=False)


@pytest.fixture(scope="session", autouse=True)
def schema_setup():
    with admin.begin() as db:
        db.execute(text(f"CREATE SCHEMA {schema}"))
    try:
        command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
        yield
    finally:
        from app.db import engine
        engine.dispose()
        with admin.begin() as db:
            db.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        admin.dispose()


@pytest.fixture(autouse=True)
def reset_throttles():
    from app.auth import limits
    limits.clear()
