"""FastAPI routes for Privacy Evaluator - Synced with Orchestrator"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import PrivacyEvalRequest, PrivacyEvalResponse
from ..core.service import PrivacyEvaluatorService

router = APIRouter(prefix="/v1", tags=["privacy"])
logger = logging.getLogger(__name__)


def get_service():
    return PrivacyEvaluatorService()


@router.post("/evaluate", response_model=PrivacyEvalResponse)
async def evaluate_privacy(
    request: PrivacyEvalRequest,
    service: PrivacyEvaluatorService = Depends(get_service)
):
    """
    Evaluate privacy risks of synthetic data compared to real data.
    
    READ-ONLY: Downloads both datasets from GCS URLs, analyzes, returns metrics.
    Does NOT create new datasets.
    
    Args via request body:
    - real_dataset_url: GCS signed URL for original/real data
    - synthetic_dataset_url: GCS signed URL for synthetic data
    - user_id: For tracking
    
    Returns privacy metrics for orchestrator parsing.
    
    Orchestrator expects response format:
    "Privacy evaluation complete. Risk level: {risk_level}. Score: {privacy_score}. Details: {metrics}"
    """
    try:
        result = service.evaluate_privacy(
            real_dataset_url=request.real_dataset_url,
            synthetic_dataset_url=request.synthetic_dataset_url
        )
        
        return PrivacyEvalResponse(
            risk_level=result["risk_level"],
            privacy_score=result["privacy_score"],
            recommendation=result["recommendation"],
            metrics=result["metrics"],
            message=result["message"],
            summary=result.get("summary", "Privacy evaluation completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Privacy evaluation failed: {e}")
        return PrivacyEvalResponse(
            risk_level="unknown",
            privacy_score=0.0,
            recommendation=f"Privacy evaluation could not complete: {str(e)[:100]}",
            metrics={},
            message=f"Privacy evaluation failed.",
            summary=f"Service error ({str(e)[:100]}). Could not assess privacy risk.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: No privacy metrics produced"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "privacy-evaluator"}
