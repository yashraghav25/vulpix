"""Pydantic schemas for Generator Service - Synced with Orchestrator"""
from typing import Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime


class TrainRequest(BaseModel):
    """Request to train a generator - uses dataset_url (GCS signed URL)"""
    dataset_url: str  # GCS signed URL (from orchestrator)
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers model_type, epochs, etc.
    model_type: Optional[str] = None
    epochs: Optional[int] = None
    batch_size: Optional[int] = None


class TrainResponse(BaseModel):
    """Response for train request"""
    generator_id: str
    status: str  # pending, running, ready, failed
    message: str


class SampleRequest(BaseModel):
    """Request to sample from a generator"""
    generator_id: str
    user_id: str  # For GCS upload path
    user_specification: Optional[str] = None  # Natural language - agent infers num_rows
    num_rows: Optional[int] = None


class SampleResponse(BaseModel):
    """Response for sample request - returns dataset_id AND dataset_url"""
    dataset_id: str
    dataset_url: str  # GCS signed URL for orchestrator to track
    rows_generated: int  # Matches orchestrator parsing
    message: str
    summary: Optional[str] = None
    trace: Optional[list] = None


class GeneratorStatusRequest(BaseModel):
    """Request to check generator status"""
    generator_id: str


class GeneratorStatusResponse(BaseModel):
    """Response with generator status"""
    generator_id: str
    status: str  # pending, running, ready, failed
    model_type: Optional[str] = None
    error: Optional[str] = None
    created_at: Optional[str] = None
    summary: Optional[str] = None
    trace: Optional[list] = None
