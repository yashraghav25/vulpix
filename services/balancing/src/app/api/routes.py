"""FastAPI routes for Balancing Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import BalanceRequest, BalanceResponse
from ..core.service import BalancingService

from ..core.tool_agent import BalancingToolAgent

router = APIRouter(prefix="/v1", tags=["balancing"])

def get_service():
    return BalancingService()

@router.post("/balance", response_model=BalanceResponse)
async def balance_dataset(
    request: BalanceRequest,
    service: BalancingService = Depends(get_service)
):
    """Balance a dataset with intelligent strategy selection"""
    try:
        # Tool agent decides strategy
        agent = BalancingToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.target_column,
            request.user_specification
        )
        
        request.strategy = request.strategy or decision.get("strategy", "simple_oversample")
        
        new_id, orig_counts, new_counts = service.balance_dataset(request)
        return BalanceResponse(
            dataset_id=new_id,
            original_counts={str(k): v for k, v in orig_counts.items()},
            new_counts={str(k): v for k, v in new_counts.items()},
            message=f"Dataset balanced using {request.strategy}"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "balancing"}
