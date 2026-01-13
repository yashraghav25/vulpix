"""FastAPI routes for Outlier Detector"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import OutlierRequest, OutlierResponse
from ..core.service import OutlierService

from ..core.tool_agent import OutlierDetectorToolAgent

router = APIRouter(prefix="/v1", tags=["outlier"])

def get_service():
    return OutlierService()

@router.post("/detect", response_model=OutlierResponse)
async def detect_outliers(
    request: OutlierRequest,
    service: OutlierService = Depends(get_service)
):
    """Detect outliers with intelligent method selection"""
    try:
        # Tool agent decides method
        agent = OutlierDetectorToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.user_specification
        )
        
        request.method = request.method or decision.get("method", "zscore")
        request.threshold = decision.get("threshold", request.threshold)
        
        result = service.detect_outliers(request)
        return OutlierResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "outlier-detector"}
