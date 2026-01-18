"""FastAPI routes for Profile Service - Synced with Orchestrator"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import (
    ProfileRequest, ProfileResponse,
    EvaluationRequest, EvaluationResponse,
    PrivacyRequest, PrivacyResponse
)
from ..core.service import ProfileService

router = APIRouter(prefix="/v1", tags=["profile"])


def get_service():
    return ProfileService()


@router.post("/profile", response_model=ProfileResponse)
async def profile_dataset(
    request: ProfileRequest,
    service: ProfileService = Depends(get_service)
):
    """
    Generate comprehensive profile/statistics of a dataset.
    
    This is a READ-ONLY operation - does NOT produce a new dataset.
    Downloads from GCS URL, analyzes, returns stats.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For tracking
    
    Returns: row_count, column_count, pii_detected, missing_percentage, etc.
    
    NOTE: Orchestrator parses response for display, but no Dataset ID or URL
    is produced since this is an analysis tool, not a transformation tool.
    """
    try:
        result = service.profile_dataset(request.dataset_url)
        return ProfileResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate_synthetic_quality(
    request: EvaluationRequest,
    service: ProfileService = Depends(get_service)
):
    """
    Compare synthetic data quality against real data.
    
    This is a READ-ONLY operation - does NOT produce a new dataset.
    Downloads both datasets, computes similarity metrics.
    
    Args via request body:
    - real_dataset_url: GCS signed URL for real/original data
    - synthetic_dataset_url: GCS signed URL for synthetic data
    
    Returns: overall_score (0-1), column-level metrics
    
    NOTE: Used after sample_generator to verify synthetic data quality.
    """
    try:
        result = service.evaluate_quality(
            real_dataset_url=request.real_dataset_url,
            synthetic_dataset_url=request.synthetic_dataset_url,
            metrics=request.metrics
        )
        return EvaluationResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/privacy_check", response_model=PrivacyResponse)
async def check_privacy(
    request: PrivacyRequest,
    service: ProfileService = Depends(get_service)
):
    """
    Assess privacy risk of a dataset.
    
    Note: This is an internal endpoint, not used by orchestrator currently.
    The evaluate_privacy tool in orchestrator uses the Privacy Evaluator service.
    """
    try:
        result = service.assess_privacy(request.dataset_url)
        return PrivacyResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "profile-service"}
