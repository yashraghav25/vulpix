"""Pydantic schemas for Imputer Service"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel

class ImputeRequest(BaseModel):
    """Request to impute missing values"""
    dataset_id: str
    strategy: Literal['auto', 'mean', 'median', 'mode', 'ml'] = 'auto'
    
class ImputeResponse(BaseModel):
    """Response"""
    original_dataset_id: str
    imputed_dataset_id: str
    cells_imputed: int
    missing_before: Dict[str, int]
    message: str
