"""Pydantic schemas for Privacy Evaluator - Synced with Orchestrator"""
from pydantic import BaseModel
from typing import Dict, Any, Optional, List


class PrivacyEvalRequest(BaseModel):
    """Request to evaluate privacy - uses dataset_urls (GCS signed URLs)"""
    real_dataset_url: str  # GCS signed URL for original data
    synthetic_dataset_url: str  # GCS signed URL for synthetic data
    user_id: str  # For tracking


class PrivacyEvalResponse(BaseModel):
    """
    Response - READ-ONLY service (no new datasets created)
    
    Orchestrator expects: risk_level, privacy_score, metrics
    """
    risk_level: str  # low, medium, high
    privacy_score: float  # 0-1 (lower = more private)
    recommendation: str  # Human-readable advice
    metrics: Dict[str, Any]  # Detailed privacy metrics
    message: str
    summary: Optional[str] = None  # LLM-generated summary (future-proofing)
    trace: Optional[List[str]] = []  # Execution trace for debugging

