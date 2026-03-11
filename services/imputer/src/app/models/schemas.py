"""Pydantic schemas for Imputer Service - Synced with Orchestrator"""
from typing import Optional, Dict
from pydantic import BaseModel


class ImputeRequest(BaseModel):
    """Request to impute missing values - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers strategy
    strategy: Optional[str] = None  # Optional override


class ImputeResponse(BaseModel):
    """Response - returns dataset_id AND dataset_url for orchestrator"""
    dataset_id: str  # New dataset ID
    dataset_url: str  # GCS signed URL for orchestrator to track
    cells_imputed: int  # Number of cells that were imputed
    missing_before: Dict[str, int]  # Missing counts per column before imputation
    Distribution_Overlap_Score: Optional[float] = None
    Data_Viability_Gain: Optional[float] = None
    Variance_Retention_Ratio: Optional[float] = None
    message: str
    summary: str
    trace: Optional[list] = []
