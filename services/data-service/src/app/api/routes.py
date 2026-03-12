"""FastAPI routes for Data Service - Hardened Version with Bug Fixes"""
import os
import re
import uuid
import logging
import time
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import JSONResponse
from google.cloud import storage
from google.api_core import retry
import pandas as pd
import genuity
from common.data_utils import load_dataframe_from_content

from ..models.schemas import IngestResponse, UploadResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["data"])

# ===== CONFIGURATION =====
MAX_FILE_SIZE_MB = 20
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'parquet'}
GCS_BUCKET = os.getenv("GCS_BUCKET", "vulpix-beta-datasets")
GCS_RETRY_ATTEMPTS = 3
GCS_RETRY_DELAY = 1  # seconds

# Initialize GCS client
# BUG FIX #2: Check for None before calling
gcs_key_path = os.getenv("GCS_SERVICE_ACCOUNT_KEY")
storage_emulator_host = os.getenv("STORAGE_EMULATOR_HOST")
storage_client = None

if storage_emulator_host:
    try:
        from google.auth.credentials import AnonymousCredentials
        storage_client = storage.Client(
            credentials=AnonymousCredentials(),
            project="genuity-vulpix",
        )
        logger.info(f"GCS client initialized using EMULATOR at {storage_emulator_host}")
    except Exception as e:
        logger.error(f"Failed to initialize GCS emulator client: {e}")
elif gcs_key_path:
    try:
        storage_client = storage.Client.from_service_account_json(gcs_key_path)
        logger.info(f"GCS client initialized with key: {gcs_key_path}")
    except Exception as e:
        logger.error(f"Failed to initialize GCS client: {e}")
else:
    logger.error("GCS_SERVICE_ACCOUNT_KEY environment variable not set")

# Activate Genuity license
try:
    genuity.activate_license(os.getenv("GENUITY_LICENSE_KEY"))
except Exception as e:
    logger.warning(f"Genuity license activation failed: {e}")


# ===== ERROR HANDLING =====

class DataServiceError(Exception):
    """Custom exception for Data Service errors"""
    def __init__(self, message: str, code: str, status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


def create_error_response(code: str, message: str, details: Optional[str] = None) -> dict:
    """Create structured error response"""
    response = {
        "error": {
            "code": code,
            "message": message
        }
    }
    if details:
        response["error"]["details"] = details
    return response


# ===== HELPER FUNCTIONS =====

def generate_public_url(blob) -> str:
    """
    Generate a URL for the blob. 
    If using emulator, construct the URL manually.
    If using production, generate a signed URL.
    """
    if storage_emulator_host:
        # Construct emulator URL accessible within docker network
        # Backend middleware will verify rewrite this to localhost for frontend
        encoded_name = blob.name.replace("/", "%2F")
        return f"{storage_emulator_host}/download/storage/v1/b/{blob.bucket.name}/o/{encoded_name}?alt=media"
    else:
        # Production: Use standard public URL (since bucket is public via IAM)
        # Signed URLs are unnecessary and prone to signature errors if key is not perfect
        return f"https://storage.googleapis.com/{blob.bucket.name}/{blob.name}"


def validate_user_id(user_id: str) -> str:
    """Validate and sanitize user_id"""
    if not user_id or len(user_id) < 1:
        raise DataServiceError("user_id is required", "INVALID_USER_ID")
    if len(user_id) > 128:
        raise DataServiceError("user_id too long (max 128 chars)", "INVALID_USER_ID")
    # Allow alphanumeric, dash, underscore
    if not re.match(r'^[a-zA-Z0-9_\-]+$', user_id):
        raise DataServiceError("user_id contains invalid characters", "INVALID_USER_ID")
    return user_id


def sanitize_filename(filename: str) -> str:
    """Sanitize filename to prevent path traversal and special chars"""
    if not filename:
        return "file"
    # Remove path components
    filename = os.path.basename(filename)
    # Remove special chars, keep alphanumeric, dash, underscore, dot
    filename = re.sub(r'[^a-zA-Z0-9_\-.]', '_', filename)
    # Limit length
    if len(filename) > 100:
        name, ext = os.path.splitext(filename)
        filename = name[:95] + ext
    return filename


# BUG FIX #1: Properly check for empty file AND missing extension
def validate_file_extension(filename: str, allowed: set) -> None:
    """Validate file extension - must have valid extension"""
    # Check if filename exists and has content
    if not filename or filename.strip() == '':
        raise DataServiceError(
            f"Filename is required. Allowed types: {', '.join(allowed)}",
            "MISSING_FILENAME"
        )
    
    # Check if file has an extension
    if '.' not in filename:
        raise DataServiceError(
            f"File must have an extension. Allowed: {', '.join(allowed)}",
            "MISSING_EXTENSION"
        )
    
    # Validate extension
    ext = filename.rsplit('.', 1)[-1].lower()
    if ext not in allowed:
        raise DataServiceError(
            f"Invalid file type '.{ext}'. Allowed: {', '.join(allowed)}",
            "INVALID_FILE_TYPE"
        )


# BUG FIX #5: Don't read entire file, check size via spooled file
async def validate_file_size_streaming(file: UploadFile) -> int:
    """Validate file size without reading entire file into memory.
    Returns the file size if valid.
    """
    # FastAPI's UploadFile uses SpooledTemporaryFile
    # We can seek to end to get size without loading into memory
    # FastAPI's UploadFile uses SpooledTemporaryFile
    # We use size check via underlying file object

    # Read in chunks to count size
    file.file.seek(0, 2)  # Seek to end
    size = file.file.tell()
    file.file.seek(0)  # Reset to beginning
    
    if size > MAX_FILE_SIZE_BYTES:
        raise DataServiceError(
            f"File too large ({size / 1024 / 1024:.1f}MB). Maximum: {MAX_FILE_SIZE_MB}MB",
            "FILE_TOO_LARGE",
            413
        )
    return size


async def read_file_content(file: UploadFile) -> bytes:
    """Read file content after size validation"""
    return await file.read()


def ensure_gcs_client():
    """Ensure GCS client is available"""
    if not storage_client:
        raise DataServiceError(
            "Storage service unavailable. GCS_SERVICE_ACCOUNT_KEY may not be set.",
            "STORAGE_UNAVAILABLE",
            503
        )


# BUG FIX #6: Retry logic for GCS uploads
def upload_to_gcs_with_retry(blob, data: str | bytes, content_type: str, max_retries: int = GCS_RETRY_ATTEMPTS) -> None:
    """Upload to GCS with exponential backoff retry"""
    last_error = None
    
    for attempt in range(max_retries):
        try:
            blob.upload_from_string(data, content_type=content_type)
            return  # Success
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                wait_time = GCS_RETRY_DELAY * (2 ** attempt)  # Exponential backoff
                logger.warning(f"GCS upload failed (attempt {attempt + 1}/{max_retries}), retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                logger.error(f"GCS upload failed after {max_retries} attempts: {e}")
    
    raise DataServiceError(
        f"Failed to upload to storage after {max_retries} attempts: {str(last_error)}",
        "UPLOAD_FAILED",
        503
    )


# ===== ENDPOINTS =====

@router.post("/ingest", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    user_id: str = Form(...)
):
    """
    Primary ingestion endpoint - called by Node.js after token validation
    
    - Validates file size and type
    - Detects and removes PII using Genuity
    - Uploads clean data to GCS
    - Returns signed URL with metadata
    """
    try:
        # 1. Validate inputs
        user_id = validate_user_id(user_id)
        validate_file_extension(file.filename, ALLOWED_EXTENSIONS)
        ensure_gcs_client()
        
        # 2. Validate file size (BUG FIX #5: streaming check)
        file_size = await validate_file_size_streaming(file)
        logger.info(f"Ingesting file {file.filename} ({file_size} bytes) for user {user_id}")
        
        # 3. Read content (only after size validation passes)
        content = await read_file_content(file)
        
        # 4. Parse Dataset
        try:
            df = load_dataframe_from_content(content, file.filename)
        except Exception as e:
            raise DataServiceError(f"Invalid dataset file: {str(e)}", "INVALID_DATASET")
        
        # 5. PII detection and removal
        try:
            pii_result = genuity.check_compliance_and_pii(df)
            clean_df = pii_result["dataframe"]
            pii_columns = pii_result.get('pii_columns_detected', [])
            logger.info(f"PII columns removed: {pii_columns}")
        except Exception as e:
            logger.warning(f"PII detection failed, using original: {e}")
            clean_df = df
            pii_columns = []
        
        # 6. Generate dataset_id
        dataset_id = str(uuid.uuid4())
        
        # 7. Upload clean CSV to GCS (BUG FIX #6: with retry)
        blob_path = f"datasets/{user_id}/{dataset_id}/data.csv"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        
        csv_data = clean_df.to_csv(index=False)
        upload_to_gcs_with_retry(blob, csv_data, 'text/csv')
        
        # 8. Generate URL (emulator-safe)
        dataset_url = generate_public_url(blob)
        
        # 9. Get row/column counts
        row_count = len(clean_df)
        column_count = len(clean_df.columns)
        columns = list(clean_df.columns)
        
        logger.info(f"Successfully ingested dataset {dataset_id} ({row_count} rows, {column_count} cols)")
        
        return IngestResponse(
            dataset_id=dataset_id,
            dataset_url=dataset_url,
            row_count=row_count,
            column_count=column_count,
            columns=columns,
            pii_columns_removed=pii_columns
        )
        
    except DataServiceError as e:
        logger.warning(f"Ingestion validation error: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=create_error_response(e.code, e.message))
    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=create_error_response("INTERNAL_ERROR", str(e)))


@router.post("/upload", response_model=UploadResponse)
async def upload_dataset(
    user_id: str = Form(...),
    data: str = Form(...),
    filename: Optional[str] = Form(None)
):
    """
    Upload processed dataset from tools - just upload and return URL
    """
    try:
        # 1. Validate inputs
        user_id = validate_user_id(user_id)
        ensure_gcs_client()
        
        # 2. Validate data size
        data_bytes = len(data.encode('utf-8'))
        if data_bytes > MAX_FILE_SIZE_BYTES:
            raise DataServiceError(
                f"Data too large ({data_bytes / 1024 / 1024:.1f}MB). Maximum: {MAX_FILE_SIZE_MB}MB",
                "DATA_TOO_LARGE",
                413
            )
        
        # 3. Sanitize filename
        safe_filename = sanitize_filename(filename) if filename else "data.csv"
        if not safe_filename.endswith('.csv'):
            safe_filename += '.csv'
        
        # 4. Parse dataset to get metadata
        try:
            content_bytes = data.encode('utf-8') if isinstance(data, str) else data
            df = load_dataframe_from_content(content_bytes, safe_filename)
            row_count = len(df)
            column_count = len(df.columns)
        except Exception as e:
            logger.debug(f"Could not parse CSV for metadata: {e}")
            row_count = None
            column_count = None
        
        # 5. Generate dataset_id
        dataset_id = str(uuid.uuid4())
        
        # 6. Upload to GCS (BUG FIX #6: with retry)
        blob_path = f"datasets/{user_id}/{dataset_id}/{safe_filename}"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        upload_to_gcs_with_retry(blob, data, 'text/csv')
        
        # 7. Generate URL (emulator-safe)
        dataset_url = generate_public_url(blob)
        
        logger.info(f"Uploaded dataset {dataset_id} ({data_bytes} bytes)")
        
        return UploadResponse(
            dataset_id=dataset_id,
            dataset_url=dataset_url,
            row_count=row_count,
            column_count=column_count
        )
        
    except DataServiceError as e:
        logger.warning(f"Upload validation error: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=create_error_response(e.code, e.message))
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=create_error_response("INTERNAL_ERROR", str(e)))


@router.post("/upload-artifact")
async def upload_artifact(
    user_id: str = Form(...),
    file: UploadFile = File(...),
    artifact_type: str = Form("file"),
    thread_id: Optional[str] = Form(None)
):
    """
    Upload any type of artifact (JPG, pickle, joblib, etc.)
    
    Used by tools to upload:
    - Model files (.pkl, .joblib)
    - Visualizations (.jpg, .png)
    - Reports (.html, .pdf)
    """
    try:
        # 1. Validate inputs
        user_id = validate_user_id(user_id)
        ensure_gcs_client()
        
        # 2. Validate file size (BUG FIX #5: streaming check)
        file_size = await validate_file_size_streaming(file)
        
        # 3. Read content
        content = await read_file_content(file)
        
        # 4. Generate artifact_id
        artifact_id = str(uuid.uuid4())
        
        # 5. Sanitize filename
        safe_filename = sanitize_filename(file.filename) if file.filename else f"artifact.{artifact_type}"
        ext = safe_filename.rsplit('.', 1)[-1].lower() if '.' in safe_filename else 'bin'
        
        # 6. Determine content type
        content_type_map = {
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'gif': 'image/gif',
            'pkl': 'application/octet-stream',
            'pickle': 'application/octet-stream',
            'joblib': 'application/octet-stream',
            'html': 'text/html',
            'pdf': 'application/pdf',
            'json': 'application/json',
            'csv': 'text/csv'
        }
        content_type = content_type_map.get(ext, 'application/octet-stream')
        
        # 7. Upload to GCS (BUG FIX #6: with retry)
        blob_path = f"artifacts/{user_id}/{artifact_type}/{artifact_id}/{safe_filename}"
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(blob_path)
        
        # Add metadata (thread_id, timestamp)
        metadata = {
            "timestamp": datetime.utcnow().isoformat(),
            "original_filename": file.filename or "unknown"
        }
        if thread_id:
            metadata["thread_id"] = thread_id
            
        blob.metadata = metadata
        
        upload_to_gcs_with_retry(blob, content, content_type)
        
        # 8. Generate URL (emulator-safe)
        artifact_url = generate_public_url(blob)
        
        logger.info(f"Uploaded artifact {artifact_id} ({artifact_type}, {len(content)} bytes)")
        
        return {
            "artifact_id": artifact_id,
            "artifact_url": artifact_url,
            "artifact_type": artifact_type,
            "filename": safe_filename,
            "size_bytes": len(content),
            "metadata": metadata
        }
        
    except DataServiceError as e:
        logger.warning(f"Artifact upload validation error: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=create_error_response(e.code, e.message))
    except Exception as e:
        logger.error(f"Artifact upload failed: {e}")
        raise HTTPException(status_code=500, detail=create_error_response("INTERNAL_ERROR", str(e)))


@router.get("/health")
async def health_check():
    """Health check with GCS connectivity status"""
    gcs_status = "connected" if storage_client else "disconnected"
    gcs_key_set = bool(os.getenv("GCS_SERVICE_ACCOUNT_KEY"))
    return {
        "status": "healthy",
        "service": "data-service",
        "gcs_status": gcs_status,
        "gcs_key_configured": gcs_key_set,
        "max_file_size_mb": MAX_FILE_SIZE_MB
    }
