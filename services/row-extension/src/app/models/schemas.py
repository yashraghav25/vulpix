from pydantic import BaseModel
from typing import Optional

class ExtendRequest(BaseModel):
    dataset_id: str
    target_size: int
    method: str = "bootstrap"  # bootstrap, noise
    noise_level: float = 0.1

class ExtendResponse(BaseModel):
    original_dataset_id: str
    extended_dataset_id: str
    original_size: int
    extended_size: int
    augmented_rows: int

class ErrorResponse(BaseModel):
    detail: str
