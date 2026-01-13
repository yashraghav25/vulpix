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
    """Generate a visualization with intelligent parameter selection"""
    try:
        # Tool agent decides parameters
        agent = VisualizationToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.user_specification
        )
        
        request.chart_type = request.chart_type or decision.get("chart_type", "auto")
        request.columns = request.columns or decision.get("columns", [])
        
        result = service.create_visualization(
            dataset_id=request.dataset_id,
            chart_type=request.chart_type,
            columns=request.columns,
            config=request.config
        )
        return VisualizationResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "visualization"}
