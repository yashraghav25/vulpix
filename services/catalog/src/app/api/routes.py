"""FastAPI routes for Catalog Service"""
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from ..core.database import get_db, engine
from ..models import models, schemas
from ..core.service import CatalogService

# Create tables on startup (for MVP simplicity)
models.Base.metadata.create_all(bind=engine)

router = APIRouter(prefix="/v1", tags=["catalog"])

def get_service(db: Session = Depends(get_db)):
    return CatalogService(db)

@router.post("/datasets", response_model=schemas.DatasetResponse)
def register_dataset(
    dataset: schemas.DatasetCreate,
    service: CatalogService = Depends(get_service)
):
    """Register or update a dataset"""
    return service.register_dataset(dataset)

@router.get("/datasets/{dataset_id}", response_model=schemas.DatasetResponse)
def get_dataset(
    dataset_id: str,
    service: CatalogService = Depends(get_service)
):
    """Get dataset details"""
    ds = service.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return ds

@router.get("/datasets", response_model=List[schemas.DatasetResponse])
def list_datasets(
    user_id: Optional[str] = Query(None, description="Filter datasets by user_id"),
    limit: int = 100,
    service: CatalogService = Depends(get_service)
):
    """List datasets, optionally filtered by user_id"""
    if user_id:
        return service.get_user_datasets(user_id, limit)
    return service.list_datasets(limit)

@router.post("/search", response_model=List[schemas.DatasetResponse])
def search_datasets(
    request: schemas.SearchRequest,
    service: CatalogService = Depends(get_service)
):
    """Search datasets"""
    return service.search_datasets(request)

@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "catalog"}
