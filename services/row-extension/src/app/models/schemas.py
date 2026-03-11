"""Pydantic schemas for Row Extension Service - Synced with Orchestrator"""
from typing import Optional
from pydantic import BaseModel


class ExtendRequest(BaseModel):
    """Request to extend dataset - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers parameters
    # Optional overrides
    target_size: Optional[int] = None  # Target total rows (must be > current)
    method: Optional[str] = None  # bootstrap, noise, hybrid, generator
    generator_type: Optional[str] = None  # tvae, ctgan, tabudiff, copula (LLM decides)
    noise_level: Optional[float] = 0.1  # For noise methods


class ExtendResponse(BaseModel):
    """Response - returns dataset_id AND dataset_url for orchestrator parsing"""
    dataset_id: str  # New extended dataset ID
    dataset_url: str  # GCS signed URL for orchestrator to track
    rows_added: int  # Number of rows added (orchestrator parses this)
    original_size: int
    extended_size: int
    method_used: str
    generator_type: Optional[str] = None  # Which generator was used
    Drift_Score: Optional[float] = None
    Noise_Fidelity: Optional[float] = None
    Augmentation_Multiplier: Optional[float] = None
    summary: Optional[str] = None  # LLM-generated summary (Gold Standard)
    message: str
    trace: Optional[list] = []  # Execution trace for debugging


