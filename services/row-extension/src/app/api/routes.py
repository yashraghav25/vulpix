"""FastAPI routes for Row Extension - Synced with Orchestrator"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ExtendRequest, ExtendResponse
from ..core.service import RowExtensionService
from ..core.tool_agent import RowExtensionToolAgent

router = APIRouter(prefix="/v1", tags=["extension"])


def get_service():
    return RowExtensionService()


@router.post("/extend", response_model=ExtendResponse)
async def extend_dataset(
    request: ExtendRequest,
    service: RowExtensionService = Depends(get_service)
):
    """
    Extend dataset by generating additional rows.
    
    Downloads from GCS URL, extends dataset, uploads to Data Service.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For GCS upload path
    - user_specification: Natural language (e.g., "double the dataset")
    
    Returns dataset_id AND dataset_url for orchestrator parsing.
    
    Orchestrator expects response format:
    "Dataset extended. Dataset ID: {dataset_id}. URL: {dataset_url}. Rows added: {rows_added}"
    """
    try:
        # Tool agent analyzes dataset and decides parameters
        agent = RowExtensionToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Merge with request overrides
        target_size = request.target_size or decision.get("target_size")
        method = request.method or decision.get("method", "generator")
        generator_type = request.generator_type or decision.get("generator_type", "tvae")
        noise_level = request.noise_level if request.noise_level is not None else decision.get("noise_level", 0.1)
        
        result = service.extend_dataset(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            target_size=target_size,
            method=method,
            generator_type=generator_type,
            noise_level=noise_level
        )
        
        return ExtendResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            rows_added=result["rows_added"],
            original_size=result["original_size"],
            extended_size=result["extended_size"],
            method_used=result["method_used"],
            generator_type=result.get("generator_type", generator_type),
            summary=result.get("summary", result["message"]),
            message=result["message"],
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return input dataset unchanged
        logger.error(f"Row extension failed catastrophically: {e}")
        return ExtendResponse(
            dataset_id="input-passthrough",
            dataset_url=request.dataset_url,
            rows_added=0,
            original_size=0,
            extended_size=0,
            method_used="failed",
            generator_type=None,
            summary=f"Service error ({str(e)[:100]}). Original data unchanged.",
            message=f"Row extension failed. Original dataset returned.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "row-extension"}
