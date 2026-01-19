"""FastAPI routes for Visualization Service - Synced with Orchestrator"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import VisualizationRequest, VisualizationResponse
from ..core.service import VisualizationService
from ..core.tool_agent import VisualizationToolAgent

router = APIRouter(prefix="/v1", tags=["visualization"])


def get_service():
    return VisualizationService()


@router.post("/visualize", response_model=VisualizationResponse)
async def create_visualization(
    request: VisualizationRequest,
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
        
        result = service.create_visualization(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            chart_type=chart_type,
            columns=columns if columns else None,
            config=request.config
        )
        
        return VisualizationResponse(
            artifact_id=result["artifact_id"],
            artifact_url=result["artifact_url"],
            chart_type=result["chart_type"],
            columns_used=result["columns_used"],
            message=result["message"],
            summary=result.get("summary", result["message"]),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "visualization"}
