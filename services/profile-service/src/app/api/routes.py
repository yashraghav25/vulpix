"""FastAPI Routes for Profile Service"""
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
async def profile_dataset(req: ProfileRequest, service: ProfileService = Depends(get_service)):
    try:
        return service.profile_dataset(req.dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate_datasets(req: EvaluationRequest, service: ProfileService = Depends(get_service)):
    try:
        return service.evaluate_quality(req.real_dataset_id, req.synthetic_dataset_id, req.metrics)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/privacy_check", response_model=PrivacyResponse)
async def check_privacy(req: PrivacyRequest, service: ProfileService = Depends(get_service)):
    try:
        return service.assess_privacy(req.dataset_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "profile-service"}
