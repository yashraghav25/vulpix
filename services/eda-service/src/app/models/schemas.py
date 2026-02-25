"""Pydantic models for EDA Service"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class EDARequest(BaseModel):
    """Request to perform EDA on a dataset"""
    dataset_url: str
    user_id: str
    user_specification: str = "full overview"


class EDAResponse(BaseModel):
    """Response with EDA results"""
    summary: str
    analyses: Dict[str, Any]
    dataset_url: str
    dataset_id: Optional[str] = None
    artifacts: Dict[str, Any] = {}
    trace: List[str] = []
    error: Optional[str] = None
    traceback: Optional[str] = None
