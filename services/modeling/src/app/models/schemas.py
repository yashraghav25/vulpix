"""Pydantic schemas for Modeling Service - Synced with Orchestrator"""
from pydantic import BaseModel
from typing import List, Optional, Dict, Any


# =============================================================================
# TRAIN MODEL
# =============================================================================

class TrainRequest(BaseModel):
    """Request to train a model - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers target, task_type, model
    # Optional overrides
    target_column: Optional[str] = None  # Agent infers from specification
    task_type: Optional[str] = None  # classification, regression
    model_type: Optional[str] = None  # xgboost, random_forest, etc.
    config: Optional[Dict[str, Any]] = None


class TrainResponse(BaseModel):
    """Response - returns model_id AND model_url for orchestrator parsing"""
    model_id: str  # Artifact ID of trained model
    model_url: str  # GCS signed URL for model artifact
    metrics: Dict[str, Any]  # Accuracy, F1, etc.
    task_type: str
    model_type: str
    target_column: str
    Primary_Eval_Metric: Optional[float] = None
    Cross_Validation_Stability: Optional[float] = None
    Feature_Utilization_Rate: Optional[float] = None
    message: str
    summary: Optional[str] = None
    trace: Optional[List[str]] = []


# =============================================================================
# PREDICT WITH MODEL
# =============================================================================

class PredictRequest(BaseModel):
    """Request to make predictions - uses model_id and dataset_url"""
    model_id: str  # ID of trained model (from previous train step)
    dataset_url: str  # GCS signed URL for data to predict on
    user_id: str  # For GCS upload path


class PredictResponse(BaseModel):
    """Response - returns dataset_id AND dataset_url with predictions"""
    dataset_id: str  # New dataset ID (with predictions column)
    dataset_url: str  # GCS signed URL for orchestrator to track
    rows_predicted: int
    message: str
    summary: Optional[str] = None
    trace: Optional[List[str]] = []
