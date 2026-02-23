"""Pydantic models for Join Service"""
from pydantic import BaseModel
from typing import Dict, Any, List


class JoinRequest(BaseModel):
    """Request to join multiple datasets"""
    dataset_urls: List[str]
    user_id: str
    user_specification: str = "Join on common columns, inner join"


class JoinResponse(BaseModel):
    """Response with joined dataset"""
    dataset_url: str = ""
    dataset_id: str = ""
    summary: str = ""
    row_count: int = 0
    column_count: int = 0
    trace: List[str] = []
