"""Pydantic schemas for Column LLM Adder"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class AddColumnRequest(BaseModel):
    """Request to generate a new column via LLM"""
    dataset_id: str
    new_column_name: str
    new_column_description: str # "Risk score 1-10" or "Summary of bio"
    column_type: str = "text" # text, numeric, categorical
    context_columns: Optional[List[str]] = None # Columns to use as input
    batch_size: int = 10

class AddColumnResponse(BaseModel):
    """Response"""
    dataset_id: str
    message: str
    validation_report: Optional[Dict[str, Any]] = None
