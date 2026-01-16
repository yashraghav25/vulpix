"""Database configuration for Catalog Service"""
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine

# Load .env from project root (6 levels up from database.py)
# Load .env from project root (6 levels up from database.py)
env_path = Path(__file__).resolve().parents[5] / '.env'
print(f"Loading .env from: {env_path}")
load_dotenv(dotenv_path=env_path)

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://user:password@localhost:5432/genuity_metadata")
print(f"DB URL: {POSTGRES_URL}")

connect_args = {}
if POSTGRES_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(POSTGRES_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
