"""Pydantic models for Profile Service - Synced with Orchestrator"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List


# =============================================================================
# PROFILE DATASET
# =============================================================================

class ProfileRequest(BaseModel):
    """Request to profile a dataset - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For tracking


class ProfileResponse(BaseModel):
    """Response with dataset statistics - matches orchestrator parsing"""
    row_count: int
    column_count: int  # Required by orchestrator
    pii_detected: bool
    pii_columns: List[str]
    missing_percentage: float  # Required by orchestrator
    columns: List[Dict[str, Any]]
    summary_stats: Dict[str, Any]


# =============================================================================
# EVALUATE SYNTHETIC QUALITY
# =============================================================================

class EvaluationRequest(BaseModel):
    """Request to evaluate synthetic data quality - uses dataset_urls"""
    real_dataset_url: str  # GCS signed URL for real data
    synthetic_dataset_url: str  # GCS signed URL for synthetic data
    metrics: Optional[List[str]] = ["distribution", "correlation"]


class EvaluationResponse(BaseModel):
    """Response with quality score - matches orchestrator parsing"""
    overall_score: float  # 0.0 to 1.0
    metrics: Dict[str, Any]  # Detailed breakdown


# =============================================================================
# PRIVACY CHECK (internal, not for orchestrator currently)
# =============================================================================

class PrivacyRequest(BaseModel):
    """Request to assess privacy risk"""
    dataset_url: str
    user_id: str


class PrivacyResponse(BaseModel):
    """Response with privacy risk assessment"""
    risk_score: float  # 0-1 (Low to High Risk)
    privacy_metrics: Dict[str, Any]
