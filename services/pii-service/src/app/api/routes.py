"""FastAPI routes for PII Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import (
    PIIDetectRequest, PIIDetectResponse,
    PIISanitizeRequest, PIISanitizeResponse,
)
from ..core.service import PIIService

router = APIRouter(prefix="/v1", tags=["pii"])


def get_service():
    return PIIService()


@router.post("/detect", response_model=PIIDetectResponse)
async def detect_pii(
    request: PIIDetectRequest,
    service: PIIService = Depends(get_service)
):
    """
    Detect PII columns in a dataset. Read-only — does not modify data.
    """
    try:
        result = service.detect(dataset_url=request.dataset_url)
        return PIIDetectResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sanitize", response_model=PIISanitizeResponse)
async def sanitize_dataset(
    request: PIISanitizeRequest,
    service: PIIService = Depends(get_service)
):
    """
    Detect PII and create a sanitized copy with PII columns removed.
    Uploads sanitized dataset to Data Service and returns new URL.
    """
    try:
        result = service.sanitize(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
        )
        return PIISanitizeResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "pii-service"}
