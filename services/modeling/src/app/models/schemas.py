from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class TrainRequest(BaseModel):
    dataset_id: str
    target_column: str
    task_type: str = "classification"  # classification, regression
    model_type: str = "xgboost"
    config: Optional[Dict[str, Any]] = None

class TrainResponse(BaseModel):
    model_id: str
    metrics: Dict[str, float]
    feature_importance: Dict[str, float]
    storage_path: str

class PredictRequest(BaseModel):
    model_id: str
    data: List[Dict[str, Any]]  # List of records

class PredictResponse(BaseModel):
    predictions: List[Any]

class ErrorResponse(BaseModel):
    detail: str
