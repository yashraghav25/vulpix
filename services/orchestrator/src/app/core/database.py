"""Database configuration for Orchestrator Service"""
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine

# Load .env from project root (6 levels up from database.py)
env_path = Path(__file__).resolve().parents[5] / '.env'
load_dotenv(dotenv_path=env_path)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Support both SQLite (default for beta) and PostgreSQL
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/vulpix.db")

# SQLite needs check_same_thread=False for FastAPI async
connect_args = {}
if "sqlite" in DATABASE_URL:
    connect_args = {"check_same_thread": False}
    # Ensure data directory exists for SQLite
    data_dir = Path("./data")
    data_dir.mkdir(exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
