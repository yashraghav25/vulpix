"""FastAPI routes for PII Service"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import (
    PIIDetectRequest, PIIDetectResponse,
    PIISanitizeRequest, PIISanitizeResponse,
)
from ..core.service import PIIService

router = APIRouter(prefix="/v1", tags=["pii"])
logger = logging.getLogger(__name__)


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
        # GRACEFUL FALLBACK: Report no PII with error context
        logger.error(f"PII detection failed: {e}")
        return PIIDetectResponse(
            pii_detected=False,
            pii_columns=[],
            reasons={},
            summary=f"PII detection failed ({str(e)[:100]}). Could not scan dataset.",
            dataset_url=request.dataset_url,
            dataset_id="scan-failed",
        )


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
        # GRACEFUL FALLBACK: Return input dataset unchanged
        logger.error(f"PII sanitization failed: {e}")
        return PIISanitizeResponse(
            pii_detected=False,
            pii_columns=[],
            reasons={},
            columns_removed=[],
            dataset_url=request.dataset_url,
            dataset_id="sanitize-failed",
            summary=f"PII sanitization failed ({str(e)[:100]}). Original dataset returned.",
            trace=[f"ERROR: {e}", "Fallback: Input data returned unchanged"],
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "pii-service"}

