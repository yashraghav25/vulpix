from pydantic import BaseModel
from typing import List, Dict, Optional, Any

class ColumnStats(BaseModel):
    mean: Optional[float]
    median: Optional[float]
    std: Optional[float]
    min: Optional[float]
    max: Optional[float]
    unique: Optional[int]

class ColumnDescriptor(BaseModel):
    name: str
    dtype: str
    semantic_type: Optional[str]
    cardinality: Optional[int]
    statistics: Optional[ColumnStats]

class Provenance(BaseModel):
    source: str
    parents: List[str]
    timestamp: str

class DatasetDescriptor(BaseModel):
    dataset_id: str
    name: str
    modality: str
    row_count: int
    columns: List[ColumnDescriptor]
    provenance: Provenance
    fingerprint: str
