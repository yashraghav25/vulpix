"""FastAPI routes for EDA Service"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import EDARequest, EDAResponse
from ..core.service import EDAService

router = APIRouter(prefix="/v1", tags=["eda"])
logger = logging.getLogger(__name__)


def get_service():
    return EDAService()


@router.post("/analyze", response_model=EDAResponse)
async def analyze_dataset(
    request: EDARequest,
    service: EDAService = Depends(get_service)
):
    """
    Perform comprehensive EDA on a dataset.

    Downloads from GCS URL, runs intelligent analysis based on user_specification.
    Includes: summary stats, correlation, distribution, outliers, hypothesis tests, narrative.
    """
    try:
        result = service.analyze(
            dataset_url=request.dataset_url,
            user_specification=request.user_specification,
            user_id=request.user_id
        )
        return EDAResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"EDA analysis failed: {e}")
        return EDAResponse(
            summary=f"EDA analysis failed ({str(e)[:100]}). Could not complete analysis.",
            analyses={},
            dataset_url=request.dataset_url,
            dataset_id="eda-failed",
            artifacts={},
            trace=[f"FATAL_ERROR: {e}", "Fallback: No analysis produced"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "eda-service"}
