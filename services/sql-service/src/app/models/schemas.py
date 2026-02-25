"""Pydantic models for SQL Service"""
from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class SQLRequest(BaseModel):
    """Request to execute natural-language SQL query"""
    dataset_url: str
    user_id: str
    user_specification: str = "Show me the first 10 rows"


class SQLResponse(BaseModel):
    """Response with query results"""
    summary: str
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    row_count: int = 0
    query_executed: str = ""
    dataset_id: Optional[str] = None
    dataset_url: Optional[str] = None
    trace: List[str] = []
