"""FastAPI routes for Insights Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import InsightsRequest, InsightsResponse
from ..core.service import InsightsService

router = APIRouter(prefix="/v1", tags=["insights"])


def get_service():
    return InsightsService()


@router.post("/generate", response_model=InsightsResponse)
async def generate_insights(
    request: InsightsRequest,
    service: InsightsService = Depends(get_service)
):
    """
    Generate business narrative and insights from a dataset.
    Uses LLM to analyze data sample + stats and produce human-readable narrative.
    """
    try:
        result = service.generate(
            dataset_url=request.dataset_url,
            user_specification=request.user_specification,
        )
        return InsightsResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "insights-service"}
