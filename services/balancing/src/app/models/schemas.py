"""Pydantic schemas for Balancing Service - Simplified"""
from typing import Optional
from pydantic import BaseModel


class BalanceRequest(BaseModel):
    """Request to balance a dataset"""
    dataset_url: str  # GCS signed URL to download data
    user_id: str  # For GCS upload path
    user_specification: str  # Natural language - service agent infers target_column and strategy


class BalanceResponse(BaseModel):
    """Response with new dataset URL"""
    dataset_id: str
    dataset_url: str
    original_counts: dict
    new_counts: dict
    strategy_used: str
    message: str
