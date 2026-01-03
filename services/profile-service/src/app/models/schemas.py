"""Pydantic models for Profile Service"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List

class ProfileRequest(BaseModel):
    dataset_id: str
    
class EvaluationRequest(BaseModel):
    real_dataset_id: str
    synthetic_dataset_id: str
    metrics: Optional[List[str]] = ["ks_test", "correlation"]

class PrivacyRequest(BaseModel):
    dataset_id: str
    dataset_type: str = "synthetic" # or 'real'

class ProfileResponse(BaseModel):
    dataset_id: str
    row_count: int
    columns: List[Dict[str, Any]]
    pii_detected: bool
    pii_columns: List[str]
    summary_stats: Dict[str, Any]

class EvaluationResponse(BaseModel):
    real_dataset_id: str
    synthetic_dataset_id: str
    overall_score: float
    metrics: Dict[str, Any]

class PrivacyResponse(BaseModel):
    dataset_id: str
    risk_score: float # 0-1 (Low to High Risk)
    privacy_metrics: Dict[str, Any]
