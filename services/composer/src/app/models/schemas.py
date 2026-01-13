"""Pydantic schemas for Composer Service"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel

class JoinOperation(BaseModel):
    """Operation: Join two datasets"""
    left_dataset_id: str
    right_dataset_id: str
    how: Literal["inner", "left", "right", "outer"] = "inner"
    on: Optional[str] = None
    left_on: Optional[str] = None
    right_on: Optional[str] = None

class ConcatOperation(BaseModel):
    """Operation: Concatenate multiple datasets"""
    dataset_ids: List[str]
    axis: int = 0
    ignore_index: bool = True

class ComposeRequest(BaseModel):
    """Request to compose a new dataset"""
    dataset_ids: List[str]
    user_specification: str
    operation_type: Optional[str] = None
    join_config: Optional[JoinOperation] = None
    concat_config: Optional[ConcatOperation] = None
    output_name: Optional[str] = None

class ComposeResponse(BaseModel):
    """Response"""
    dataset_id: str
    message: str
