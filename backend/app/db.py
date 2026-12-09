from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .config import DATABASE_URL

if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL or initialize the local PostgreSQL cluster.")
engine = create_engine(DATABASE_URL, pool_pre_ping=True, hide_parameters=True)
Session = sessionmaker(engine, expire_on_commit=False)
