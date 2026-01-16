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

POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://user:password@localhost:5432/genuity_metadata")

engine = create_engine(POSTGRES_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

