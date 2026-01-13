"""Pydantic schemas for Imputer Service"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel

class ImputeRequest(BaseModel):
    """Request to impute missing values"""
    dataset_id: str
    user_specification: str
    strategy: Optional[str] = None
    
class ImputeResponse(BaseModel):
    """Response"""
    original_dataset_id: str
    imputed_dataset_id: str
    cells_imputed: int
    missing_before: Dict[str, int]
    message: str
