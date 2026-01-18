"""Pydantic schemas for Data Service API - Hardened Version"""
from pydantic import BaseModel
from typing import Optional, List


class IngestResponse(BaseModel):
    """Response from /ingest endpoint with full metadata"""
    dataset_id: str
    dataset_url: str
    row_count: int
    column_count: int
    columns: List[str]
    pii_columns_removed: List[str] = []


class UploadResponse(BaseModel):
    """Response from /upload endpoint"""
    dataset_id: str
    dataset_url: str
    row_count: Optional[int] = None
    column_count: Optional[int] = None


class ArtifactResponse(BaseModel):
    """Response from /upload-artifact endpoint"""
    artifact_id: str
    artifact_url: str
    artifact_type: str
    filename: str
    size_bytes: int
