from pydantic import BaseModel
from typing import Dict, List

class ToolSpec(BaseModel):
    name: str
    description: str
    service: str
    endpoint: str
    method: str
    inputs: Dict[str, str]
    outputs: Dict[str, str]
    modalities: List[str]
    timeout: int
    version: str
