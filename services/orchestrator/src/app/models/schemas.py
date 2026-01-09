"""Pydantic models for Orchestrator API"""
from pydantic import BaseModel
from typing import Optional, Dict, List

class AgentRequest(BaseModel):
    input: str  # User query
    thread_id: Optional[str] = None  # For conversation state
    uploaded_dataset_ids: List[str] = []  # Dataset IDs from frontend (can be empty)
    user_id: Optional[str] = None  # User identifier

class AgentResponse(BaseModel):
    response: str
    thread_id: str
    plan: Optional[List[Dict]] = None
