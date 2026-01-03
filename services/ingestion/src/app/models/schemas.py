"""Pydantic schemas for Ingestion Service"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class ColumnType(str, Enum):
    """Column data types"""
    CONTINUOUS = "continuous"
    CATEGORICAL = "categorical"
    BINARY = "binary"
    DATETIME = "datetime"
    TEXT = "text"


class ColumnMetadata(BaseModel):
    """Metadata for a single column"""
    name: str
    dtype: str
    semantic_type: ColumnType
    nunique: int
    missing_count: int
    missing_percentage: float
    statistics: Optional[Dict[str, Any]] = None


class DatasetMetadata(BaseModel):
    """Complete dataset metadata"""
    dataset_id: str
    name: str
    row_count: int
    column_count: int
    columns: List[ColumnMetadata]
    storage_path: str
    file_size_bytes: int
    created_at: datetime
    fingerprint: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)


class UploadResponse(BaseModel):
    """Response for file upload"""
    dataset_id: str
    name: str
    row_count: int
    column_count: int
    columns: List[ColumnMetadata]
    storage_path: str
    message: str = "Dataset uploaded successfully"


class DatasetListResponse(BaseModel):
    """Response for listing datasets"""
    datasets: List[DatasetMetadata]
    total: int


class ErrorResponse(BaseModel):
    """Error response schema"""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None

class IngestUrlRequest(BaseModel):
    url: str
    name: Optional[str] = None
