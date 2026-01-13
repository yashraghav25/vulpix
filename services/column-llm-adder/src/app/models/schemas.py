"""Pydantic schemas for Column LLM Adder"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class AddColumnRequest(BaseModel):
    """Request to generate a new column via LLM"""
    dataset_id: str
    new_column_name: str
    user_specification: str
    column_type: Optional[str] = None
    context_columns: Optional[List[str]] = None 
    batch_size: int = 10

class AddColumnResponse(BaseModel):
    """Response"""
    dataset_id: str
    message: str
    validation_report: Optional[Dict[str, Any]] = None
