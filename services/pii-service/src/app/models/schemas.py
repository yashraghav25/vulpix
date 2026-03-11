"""Pydantic models for PII Service"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class PIIDetectRequest(BaseModel):
    """Request to detect PII columns in a dataset"""
    dataset_url: str
    user_id: str


class PIIDetectResponse(BaseModel):
    """Response with detected PII columns"""
    pii_detected: bool
    pii_columns: List[str] = []
    reasons: Dict[str, str] = {}
    summary: str = ""
    dataset_url: str = ""
    dataset_id: str = ""
    Entity_Detection_Rate: Optional[float] = None
    Detector_Confidence: Optional[float] = None
    Safe_Data_Yield: Optional[float] = None


class PIISanitizeRequest(BaseModel):
    """Request to detect and remove PII, returning sanitized dataset"""
    dataset_url: str
    user_id: str
    user_specification: str = "Detect and remove all PII"


class PIISanitizeResponse(BaseModel):
    """Response with sanitized dataset URL"""
    pii_detected: bool
    pii_columns: List[str] = []
    reasons: Dict[str, str] = {}
    columns_removed: List[str] = []
    dataset_url: str = ""
    dataset_id: str = ""
    summary: str = ""
    trace: List[str] = []
    Entity_Detection_Rate: Optional[float] = None
    Detector_Confidence: Optional[float] = None
    Safe_Data_Yield: Optional[float] = None
