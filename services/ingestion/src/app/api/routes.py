"""FastAPI routes for Ingestion Service"""
from fastapi import APIRouter, File, UploadFile, HTTPException, Form
from typing import Optional
import tempfile
import os

from ..core.service import IngestionService
from ..models.schemas import UploadResponse, ErrorResponse, DatasetMetadata

router = APIRouter(prefix="/v1", tags=["ingestion"])

# Initialize service (singleton pattern)
service = None

def get_service() -> IngestionService:
    """Get or create service instance"""
    global service
    if service is None:
        service = IngestionService()
    return service


@router.post("/upload", response_model=UploadResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None)
):
    """
    Upload a dataset file (CSV, Parquet, or Excel)
    
    Args:
        file: Dataset file to upload
        name: Optional dataset name (defaults to filename)
    
    Returns:
        Dataset metadata including ID, schema, and storage location
    """
    try:
        svc = get_service()
        
        # Validate file extension
        allowed_extensions = {'.csv', '.parquet', '.xlsx', '.xls'}
        file_ext = os.path.splitext(file.filename)[1].lower()
        
        if file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format: {file_ext}. Allowed: {allowed_extensions}"
            )
        
        # Save uploaded file to temporary location
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp.flush()
            tmp_path = tmp.name
        
        try:
            # Process upload
            metadata = svc.process_upload(
                file_path=tmp_path,
                filename=file.filename,
                dataset_name=name
            )
            
            return UploadResponse(
                dataset_id=metadata.dataset_id,
                name=metadata.name,
                row_count=metadata.row_count,
                column_count=metadata.column_count,
                columns=metadata.columns,
                storage_path=metadata.storage_path,
                message=f"Dataset '{metadata.name}' uploaded successfully"
            )
        
        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process upload: {str(e)}"
        )

from ..models.schemas import IngestUrlRequest
import requests

@router.post("/ingest_url", response_model=UploadResponse)
async def ingest_from_url(request: IngestUrlRequest):
    """Ingest dataset from a public URL"""
    try:
        # Download file
        resp = requests.get(request.url, stream=True)
        resp.raise_for_status()
        
        # Guess extension from URL or header
        filename = request.url.split("/")[-1]
        if "." not in filename:
            filename += ".csv" # Default fallback
            
        file_ext = os.path.splitext(filename)[1].lower()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            for chunk in resp.iter_content(chunk_size=8192):
                tmp.write(chunk)
            tmp_path = tmp.name
            
        try:
             svc = get_service()
             metadata = svc.process_upload(
                 file_path=tmp_path,
                 filename=filename,
                 dataset_name=request.name or filename
             )
             return UploadResponse(
                dataset_id=metadata.dataset_id,
                name=metadata.name,
                row_count=metadata.row_count,
                column_count=metadata.column_count,
                columns=metadata.columns,
                storage_path=metadata.storage_path,
                message=f"Dataset ingested from URL successfully"
            )
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest from URL: {e}")


@router.get("/datasets/{dataset_id}", response_model=DatasetMetadata)
async def get_dataset_metadata(dataset_id: str):
    """
    Get metadata for a specific dataset
    
    Args:
        dataset_id: UUID of the dataset
    
    Returns:
        Dataset metadata
    """
    try:
        svc = get_service()
        
        # For now, this would need to query the catalog service
        # Simplified implementation - would need database integration
        raise HTTPException(
            status_code=501,
            detail="Catalog integration pending. Use catalog service to query metadata."
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve dataset: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check Genuity activation
        import genuity
        is_activated = genuity.check_activation()
        
        return {
            "status": "healthy",
            "service": "ingestion",
            "genuity_activated": is_activated
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }
