"""FastAPI routes for Imputer Service - Synced with Orchestrator"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ImputeRequest, ImputeResponse
from ..core.service import ImputerService
from ..core.tool_agent import ImputerToolAgent

router = APIRouter(prefix="/v1", tags=["imputer"])
logger = logging.getLogger(__name__)


def get_service():
    return ImputerService()


@router.post("/impute", response_model=ImputeResponse)
async def impute_dataset(
    request: ImputeRequest,
    service: ImputerService = Depends(get_service)
):
    """
    Impute missing values in a dataset.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For GCS upload path
    - user_specification: Natural language request
    
    Returns dataset_id AND dataset_url for orchestrator to track.
    """
    try:
        # Tool agent analyzes dataset and decides strategy
        agent = ImputerToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Use request override if specified, otherwise use agent decision
        strategy = request.strategy or decision.get("strategy", "auto")
        
        result = service.impute_missing_values(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            strategy=strategy
        )
        
        return ImputeResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            cells_imputed=result["cells_imputed"],
            missing_before=result["missing_before"],
            message=result["message"],
            summary=result.get("summary", "Imputation completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return input dataset unchanged
        logger.error(f"Imputation failed catastrophically: {e}")
        return ImputeResponse(
            dataset_id="input-passthrough",
            dataset_url=request.dataset_url,
            cells_imputed=0,
            missing_before={},
            message=f"Imputation failed. Original dataset returned with missing values.",
            summary=f"Service error ({str(e)[:100]}). Original data unchanged.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "imputer"}
