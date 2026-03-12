"""Pydantic schemas for Generator Service - Unified Generate Endpoint"""
from typing import Optional
from pydantic import BaseModel


class GenerateRequest(BaseModel):
    """Request for unified generate endpoint (train + sample in one call)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers all params
    model_type: Optional[str] = None  # ctgan, tvae, copula, tabudiff
    epochs: Optional[int] = None  # Training epochs (default: 500)
    batch_size: Optional[int] = None  # Batch size (default: 500)
    num_rows: Optional[int] = None  # Number of synthetic rows to generate (default: 1000)


class GenerateResponse(BaseModel):
    """Response for unified generate endpoint - returns synthetic dataset directly"""
    dataset_id: str  # ID of generated synthetic dataset
    dataset_url: str  # GCS signed URL for orchestrator to track
    rows_generated: int  # Number of synthetic rows created
    model_type: str  # Which model was used (may differ from request due to auto-downgrade)
    Dataset_Augmentation_Multiplier: Optional[float] = None
    message: str  # Human-readable message
    summary: Optional[str] = None  # LLM-generated summary
    trace: Optional[list] = None  # Execution trace for debugging
    Marginal_KS_Score: Optional[float] = None
    Volume_Expansion_Ratio: Optional[float] = None
    Correlation_Matrix_Distance: Optional[float] = None
