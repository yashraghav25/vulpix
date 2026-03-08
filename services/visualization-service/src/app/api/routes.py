"""FastAPI routes for Visualization Service - Synced with Orchestrator"""
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Header
from ..models.schemas import VisualizationRequest, VisualizationResponse
from ..core.service import VisualizationService
from ..core.tool_agent import VisualizationToolAgent

router = APIRouter(prefix="/v1", tags=["visualization"])
logger = logging.getLogger(__name__)


def get_service():
    return VisualizationService()


@router.post("/visualize", response_model=VisualizationResponse)
async def create_visualization(
    request: VisualizationRequest,
    x_thread_id: Optional[str] = Header(None, alias="X-Thread-ID"),
    service: VisualizationService = Depends(get_service)
):
    """
    Generate a visualization/chart for a dataset.
    
    Downloads from GCS URL, creates chart, uploads to Data Service /upload-artifact.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For GCS upload path
    - user_specification: Natural language (e.g., "show histogram of age")
    
    Returns artifact_id AND artifact_url for orchestrator parsing.
    
    Orchestrator expects response format:
    "Visualization created. Artifact ID: {artifact_id}. Artifact URL: {artifact_url}. Type: {chart_type}"
    """
    try:
        # Tool agent analyzes dataset and decides chart type
        agent = VisualizationToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Merge with request overrides
        chart_type = request.chart_type or decision.get("chart_type", "auto")
        columns = request.columns or decision.get("columns", [])
        
        # Get suggested charts from LLM if available
        suggested_charts = decision.get("suggested_charts", [])
        
        # Update config with suggested charts
        config = request.config or {}
        if suggested_charts:
            config["suggested_charts"] = suggested_charts
        
        result = service.create_visualization(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            chart_type=chart_type,
            columns=columns if columns else None,
            config=config,
            thread_id=x_thread_id
        )
        
        return VisualizationResponse(
            artifact_id=result.get("artifact_id"),
            artifact_url=result.get("artifact_url"),
            artifacts=result.get("artifacts"),
            chart_type=result["chart_type"],
            columns_used=result["columns_used"],
            message=result["message"],
            summary=result.get("summary", result["message"]),
            trace=result.get("trace", []),
            metadata=result.get("metadata", {})
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return empty visualization with error context
        logger.error(f"Visualization failed: {e}")
        return VisualizationResponse(
            artifact_id=None,
            artifact_url=None,
            artifacts=None,
            chart_type="error",
            columns_used=[],
            message=f"Visualization failed. No charts generated.",
            summary=f"Service error ({str(e)[:100]}). Could not create charts.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: No charts produced"],
            metadata={}
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "visualization"}
