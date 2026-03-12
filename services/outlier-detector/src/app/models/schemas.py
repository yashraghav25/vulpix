"""Pydantic schemas for Outlier Detector - Synced with Orchestrator"""
from typing import Optional, List, Dict
from pydantic import BaseModel


class OutlierRequest(BaseModel):
    """Request to detect outliers - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers method
    # Optional overrides
    method: Optional[str] = None  # iqr, zscore, isolation_forest
    threshold: Optional[float] = None  # e.g., 1.5 for IQR, 3.0 for z-score
    columns: Optional[List[str]] = None  # If None, analyze all numeric columns
    action: Optional[str] = None  # flag, remove, cap


class OutlierResponse(BaseModel):
    """Response - returns dataset_id AND dataset_url for orchestrator parsing"""
    dataset_id: str  # New dataset ID (with outliers handled)
    dataset_url: str  # GCS signed URL for orchestrator to track
    outlier_count: int  # Total outliers found
    total_rows: int
    outlier_percentage: float
    outliers_by_column: Dict[str, int]
    Skewness_Reduction: Optional[float] = None
    Density_Concentration_Gain: Optional[float] = None
    Signal_Clarity_Index: Optional[float] = None
    action_taken: str  # What was done: flagged, removed, capped
    message: str
    summary: Optional[str] = None  # LLM-generated summary
    trace: Optional[List[str]] = []  # Execution trace
