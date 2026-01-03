from pydantic import BaseModel
from typing import Dict, Any, Optional

class PrivacyEvalRequest(BaseModel):
    real_dataset_id: str
    synthetic_dataset_id: str

class PrivacyEvalResponse(BaseModel):
    privacy_score: float
    risk_level: str
    recommendation: str
    metrics: Dict[str, Any]
    real_dataset_id: str
    synthetic_dataset_id: str

class ErrorResponse(BaseModel):
    detail: str
