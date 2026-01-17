"""Pydantic schemas for Data Service"""
from pydantic import BaseModel

class IngestResponse(BaseModel):
    """Response from ingest endpoint"""
    dataset_id: str
    dataset_url: str

class UploadResponse(BaseModel):
    """Response from upload endpoint"""
    dataset_id: str
    dataset_url: str

class DownloadResponse(BaseModel):
    """Response from download endpoint"""
    dataset_id: str
    dataset_url: str
