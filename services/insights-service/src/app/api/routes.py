"""FastAPI routes for Insights Service"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import InsightsRequest, InsightsResponse
from ..core.service import InsightsService

router = APIRouter(prefix="/v1", tags=["insights"])
logger = logging.getLogger(__name__)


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
        logger.error(f"Insights generation failed: {e}")
        return InsightsResponse(
            insights=f"Could not generate insights. Error: {str(e)[:200]}",
            focus="error",
            summary=f"Insights generation failed ({str(e)[:100]}). Could not analyze dataset.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: No insights produced"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "insights-service"}
