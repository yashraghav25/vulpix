"""Pydantic schemas for Generator Service"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from datetime import datetime

class TrainRequest(BaseModel):
    """Request to train a generator"""
    dataset_id: str
    user_specification: str
    model_type: Optional[str] = None
    epochs: Optional[int] = None
    batch_size: Optional[int] = None
    # Optional hyperparams
    params: Dict[str, Any] = {}

class SampleRequest(BaseModel):
    """Request to sample from a generator"""
    generator_id: str
    user_specification: str
    num_rows: Optional[int] = None

class GeneratorMetadata(BaseModel):
    """Metadata for a trained generator"""
    generator_id: str
    dataset_id: str
    model_type: str
    status: str # training, ready, failed
    created_at: datetime
    error: Optional[str] = None
    metrics: Optional[Dict[str, float]] = None

class TrainResponse(BaseModel):
    """Response for train request"""
    generator_id: str
    status: str
    message: str

class SampleResponse(BaseModel):
    """Response for sample request"""
    dataset_id: str
    message: str
