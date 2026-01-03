from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import PrivacyEvalRequest, PrivacyEvalResponse
from ..core.service import PrivacyEvaluatorService

router = APIRouter(prefix="/v1", tags=["privacy"])

def get_service():
    return PrivacyEvaluatorService()

@router.post("/evaluate", response_model=PrivacyEvalResponse)
async def evaluate_privacy(
    request: PrivacyEvalRequest,
    service: PrivacyEvaluatorService = Depends(get_service)
):
    """Evaluate privacy risks of synthetic data"""
    try:
        result = service.evaluate_privacy(
            real_dataset_id=request.real_dataset_id,
            synthetic_dataset_id=request.synthetic_dataset_id
        )
        return PrivacyEvalResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "privacy-evaluator"}
