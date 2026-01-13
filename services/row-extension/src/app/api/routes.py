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
    """Extend dataset size with intelligent parameter selection"""
    try:
        # Tool agent decides parameters
        agent = RowExtensionToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.user_specification
        )
        
        request.target_size = request.target_size or decision.get("target_size", 2000)
        request.method = request.method or decision.get("method", "bootstrap")
        request.noise_level = decision.get("noise_level", request.noise_level)
        
        result = service.extend_dataset(
            dataset_id=request.dataset_id,
            target_size=request.target_size,
            method=request.method,
            noise_level=request.noise_level
        )
        return ExtendResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "row-extension"}
