"""FastAPI routes for Outlier Detector - Synced with Orchestrator"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import OutlierRequest, OutlierResponse
from ..core.service import OutlierService
from ..core.tool_agent import OutlierDetectorToolAgent

router = APIRouter(prefix="/v1", tags=["outlier"])
logger = logging.getLogger(__name__)


def get_service():
    return OutlierService()


@router.post("/detect", response_model=OutlierResponse)
async def detect_outliers(
    request: OutlierRequest,
    service: OutlierService = Depends(get_service)
):
    """
    Detect and handle outliers in a dataset.
    
    Downloads from GCS URL, detects outliers, applies action, uploads to Data Service.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For GCS upload path
    - user_specification: Natural language (e.g., "remove outliers using IQR")
    
    Returns dataset_id AND dataset_url for orchestrator parsing.
    
    Orchestrator expects response format:
    "Outlier detection complete. Dataset ID: {dataset_id}. URL: {dataset_url}. Outliers found: {outlier_count}"
    """
    try:
        # Tool agent analyzes dataset and decides parameters
        agent = OutlierDetectorToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Merge with request overrides
        method = request.method or decision.get("method", "iqr")
        threshold = request.threshold or decision.get("threshold", 1.5)
        action = request.action or decision.get("action", "flag")
        
        result = service.detect_outliers(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            method=method,
            threshold=threshold,
            columns=request.columns,
            action=action
        )
        
        return OutlierResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            outlier_count=result["outlier_count"],
            total_rows=result["total_rows"],
            outlier_percentage=result["outlier_percentage"],
            outliers_by_column=result["outliers_by_column"],
            action_taken=result["action_taken"],
            message=result["message"],
            summary=result.get("summary", "Outlier detection completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return input dataset unchanged
        logger.error(f"Outlier detection failed catastrophically: {e}")
        return OutlierResponse(
            dataset_id="input-passthrough",
            dataset_url=request.dataset_url,
            outlier_count=0,
            total_rows=0,
            outlier_percentage=0.0,
            outliers_by_column={},
            action_taken="none (failed)",
            message=f"Outlier detection failed. Original dataset returned.",
            summary=f"Service error ({str(e)[:100]}). Original data unchanged.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "outlier-detector"}
