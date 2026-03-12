"""Pydantic schemas for Column LLM Adder - Synced with Orchestrator"""
from typing import Optional, List
from pydantic import BaseModel


class AddColumnRequest(BaseModel):
    """Request to generate a new TEXT column via LLM - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language describing what column to add
    # Optional overrides (agent infers if not provided)
    new_column_name: Optional[str] = None
    context_columns: Optional[List[str]] = None  # Which columns to use as context


class AddColumnResponse(BaseModel):
    """Response - returns dataset_id AND dataset_url for orchestrator parsing"""
    dataset_id: str  # New dataset ID
    dataset_url: str  # GCS signed URL for orchestrator to track
    column_added: str  # Name of the column that was added
    rows_generated: int  # Number of rows with LLM-generated text (5 for free)
    message: str
    summary: str
    trace: Optional[list] = []
    LLM_Formatting_Consistency: Optional[float] = None
    Categorical_Cardinality_Ratio: Optional[float] = None
    Row_Completion_Rate: Optional[float] = None
