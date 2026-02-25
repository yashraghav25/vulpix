"""Pydantic schemas for Visualization Service - Synced with Orchestrator"""
from pydantic import BaseModel
from typing import List, Optional, Dict, Any


class VisualizationRequest(BaseModel):
    """Request to create a visualization - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers chart_type, columns
    chart_type: Optional[str] = None  # Optional override
    columns: Optional[List[str]] = None  # Optional: specific columns
    config: Optional[Dict[str, Any]] = None  # Optional: title, colors, etc.


class VisualizationResponse(BaseModel):
    """Response - returns artifact_id AND artifact_url for orchestrator parsing"""
    artifact_id: Optional[str] = None  # ID of uploaded artifact (primary)
    artifact_url: Optional[str] = None  # GCS signed URL for artifact (primary)
    artifacts: Optional[Dict[str, Dict[str, Any]]] = None  # Dict of all artifacts if multiple generated
    chart_type: str  # e.g., histogram, scatter, correlation
    columns_used: List[str]  # Columns that were visualized
    message: str
    summary: Optional[str] = None  # LLM-generated summary
    trace: Optional[List[str]] = None  # Execution trace for debugging
    metadata: Optional[Dict[str, Any]] = None  # Metadata (timestamp, thread_id)


class ErrorResponse(BaseModel):
    detail: str
