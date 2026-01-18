"""SQLAlchemy models for Orchestrator Service - Cleaned Up"""
from sqlalchemy import Column, String, DateTime, JSON, Text
from datetime import datetime
from ..core.database import Base


class Conversation(Base):
    """
    Stores conversation history and persistent state.
    
    Key Design:
    - chat_messages: Append-only array of messages
    - state_snapshot: Full AgentState, persisted between requests
    - No redundant dataset_map (removed - info lives in state_snapshot.datasets)
    """
    __tablename__ = "conversations"

    thread_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Conversation messages: [{role, content, timestamp}]
    chat_messages = Column(JSON, default=list)
    
    # Full AgentState snapshot - persisted across requests
    # Contains: datasets, artifacts, workflow_steps, scratchpad (cumulative)
    state_snapshot = Column(JSON, default=dict)
    
    # User preferences (future use)
    preferences = Column(JSON, default=dict)
