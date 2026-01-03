"""Pydantic models for Orchestrator API"""
from pydantic import BaseModel
from typing import Optional, Dict, List

class AgentRequest(BaseModel):
    input: str # User query
    thread_id: Optional[str] = "default" # For conversation state
    
class AgentResponse(BaseModel):
    response: str
    thread_id: str
    plan: Optional[List[Dict]] = None
