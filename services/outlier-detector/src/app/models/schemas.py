"""Pydantic schemas for Outlier Detector"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel

class OutlierRequest(BaseModel):
    """Request to detect outliers"""
    dataset_id: str
    user_specification: str
    method: Optional[str] = None
    threshold: float = 1.5 
    columns: Optional[List[str]] = None # If None, analyze all numeric columns

class OutlierResponse(BaseModel):
    """Response"""
    dataset_id: str
    total_rows: int
    outlier_count: int
    outlier_percentage: float
    outliers_by_column: Dict[str, int]
    # Optionally return indices or a new dataset ID with outliers removed/flagged?
    # Let's return a flagged dataset ID
    flagged_dataset_id: str
    message: str
