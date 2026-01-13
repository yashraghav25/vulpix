"""Pydantic schemas for Balancing Service"""
from typing import Optional, Literal
from pydantic import BaseModel

class BalanceRequest(BaseModel):
    """Request to balance a dataset"""
    dataset_id: str
    target_column: str
    user_specification: str
    strategy: Optional[str] = None
    
class BalanceResponse(BaseModel):
    """Response"""
    dataset_id: str # New dataset ID
    original_counts: dict
    new_counts: dict
    message: str
