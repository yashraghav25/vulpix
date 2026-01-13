from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class VisualizationRequest(BaseModel):
    dataset_id: str
    user_specification: str
    chart_type: Optional[str] = None
    columns: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None

class VisualizationResponse(BaseModel):
    visualization_id: str
    dataset_id: str
    chart_type: str
    columns: List[str]
    storage_path: str
    output_format: str
    interactive: bool

class ErrorResponse(BaseModel):
    detail: str
