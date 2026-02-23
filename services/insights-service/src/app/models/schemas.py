"""Pydantic models for Insights Service"""
from pydantic import BaseModel
from typing import Dict, Any, List


class InsightsRequest(BaseModel):
    """Request to generate insights from a dataset"""
    dataset_url: str
    user_id: str
    user_specification: str = "general overview"


class InsightsResponse(BaseModel):
    """Response with narrative insights"""
    insights: str
    focus: str = ""
    summary: str = ""
    trace: List[str] = []
