"""SQLAlchemy models for Orchestrator Service"""
from sqlalchemy import Column, String, DateTime, JSON
from datetime import datetime
from ..core.database import Base

class Conversation(Base):
    """Stores conversation history and state"""
    __tablename__ = "conversations"

    thread_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Conversation data stored as JSONB
    chat_messages = Column(JSON, default=list)  # Array of {role, content, timestamp}
    state_snapshot = Column(JSON, default=dict)  # Full AgentState snapshot
    dataset_map = Column(JSON, default=dict)    # Logical name -> dataset ID mapping
    preferences = Column(JSON, default=dict)    # User preferences

