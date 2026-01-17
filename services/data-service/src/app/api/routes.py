"""FastAPI routes for Data Service"""
import os
import io
import uuid
import logging
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from google.cloud import storage
import pandas as pd
import genuity

from ..models.schemas import IngestResponse, UploadResponse, DownloadResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["data"])

# Initialize GCS client
storage_client = storage.Client.from_service_account_json(
    os.getenv("GCS_SERVICE_ACCOUNT_KEY")
)
GCS_BUCKET = os.getenv("GCS_BUCKET", "vulpix-beta-datasets")

# Activate Genuity license
try:
    genuity.activate_license(os.getenv("GENUITY_LICENSE_KEY"))
except Exception as e:
    logger.warning(f"Genuity license activation failed: {e}")


@router.post("/ingest", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    user_id: str = Form(...)
):
    """
    Primary ingestion endpoint - called by Node.js after token validation
    
    - Detects and removes PII using Genuity
    - Uploads clean data to GCS
    - Returns signed URL
    """
    try:
        # 1. Read file
        logger.info(f"Ingesting file {file.filename} for user {user_id}")
        df = pd.read_csv(file.file)
        
        # 2. PII detection and removal
        pii_result = genuity.check_compliance_and_pii(df)
        clean_df = pii_result["dataframe"]  # PII removed
        logger.info(f"PII columns removed: {pii_result['pii_columns_detected']}")
        
        # 3. Generate dataset_id
        dataset_id = str(uuid.uuid4())
        
        # 4. Upload clean CSV to GCS
        blob_path = f"datasets/{user_id}/{dataset_id}/data.csv"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        
        csv_data = clean_df.to_csv(index=False)
        blob.upload_from_string(csv_data, content_type='text/csv')
        
        # 5. Generate signed URL (1 year)
        dataset_url = blob.generate_signed_url(
            version="v2",
            expiration=timedelta(days=365),
            method="GET"
        )
        
        logger.info(f"Successfully ingested dataset {dataset_id}")
        
        return IngestResponse(
            dataset_id=dataset_id,
            dataset_url=dataset_url
        )
        
    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload", response_model=UploadResponse)
async def upload_dataset(
    user_id: str = Form(...),
    data: str = Form(...)
):
    """
    Upload processed dataset from tools - just upload and return URL
    """
    try:
        # 1. Generate dataset_id
        dataset_id = str(uuid.uuid4())
        
        # 2. Upload to GCS
        blob_path = f"datasets/{user_id}/{dataset_id}/data.csv"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        blob.upload_from_string(data, content_type='text/csv')
        
        # 3. Generate signed URL (1 year)
        dataset_url = blob.generate_signed_url(
            version="v2",
            expiration=timedelta(days=365),
            method="GET"
        )
        
        logger.info(f"Uploaded dataset {dataset_id}")
        
        return UploadResponse(
            dataset_id=dataset_id,
            dataset_url=dataset_url
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-artifact")
async def upload_artifact(
    user_id: str = Form(...),
    file: UploadFile = File(...),
    artifact_type: str = Form("file")  # model, visualization, report, etc.
):
    """
    Upload any type of artifact (JPG, pickle, joblib, etc.)
    
    Used by tools to upload:
    - Model files (.pkl, .joblib)
    - Visualizations (.jpg, .png)
    - Reports (.html, .pdf)
    - Any other artifacts
    """
    try:
        # 1. Generate artifact_id
        artifact_id = str(uuid.uuid4())
        
        # 2. Determine file extension and content type
        filename = file.filename or "artifact"
        ext = filename.split('.')[-1] if '.' in filename else 'bin'
        
        content_type_map = {
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'pkl': 'application/octet-stream',
            'pickle': 'application/octet-stream',
            'joblib': 'application/octet-stream',
            'html': 'text/html',
            'pdf': 'application/pdf',
            'json': 'application/json'
        }
        content_type = content_type_map.get(ext.lower(), 'application/octet-stream')
        
        # 3. Upload to GCS
        blob_path = f"artifacts/{user_id}/{artifact_type}/{artifact_id}/{filename}"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        
        # Read file content
        file_content = await file.read()
        blob.upload_from_string(file_content, content_type=content_type)
        
        # 4. Generate signed URL (1 year)
        artifact_url = blob.generate_signed_url(
            version="v2",
            expiration=timedelta(days=365),
            method="GET"
        )
        
        logger.info(f"Uploaded artifact {artifact_id} ({artifact_type})")
        
        return {
            "artifact_id": artifact_id,
            "artifact_url": artifact_url,
            "artifact_type": artifact_type,
            "filename": filename
        }
        
    except Exception as e:
        logger.error(f"Artifact upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{dataset_id}", response_model=DownloadResponse)
async def get_dataset_url(
    dataset_id: str,
    user_id: str
):
    """
    Generate fresh signed URL if old one expired
    """
    try:
        blob_path = f"datasets/{user_id}/{dataset_id}/data.csv"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        
        # Check if exists
        if not blob.exists():
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        # Generate fresh URL (1 year)
        url = blob.generate_signed_url(
            version="v2",
            expiration=timedelta(days=365),
            method="GET"
        )
        
        return DownloadResponse(
            dataset_id=dataset_id,
            dataset_url=url
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Download URL generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "data-service"}
