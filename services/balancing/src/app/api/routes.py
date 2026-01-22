"""FastAPI routes for Balancing Service - Simplified"""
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
        # Tool agent analyzes dataset and decides target_column + strategy
        agent = BalancingToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )

        target_column = decision.get("target_column")
        strategy = decision.get("strategy", "simple_oversample")
        reason = decision.get("reason", "Heuristic or Default Strategy")

        if not target_column:
            raise ValueError("Could not identify target column from specification")

        # Balance and get new dataset info
        result = service.balance_dataset(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            target_column=target_column,
            strategy=strategy,
            reason=reason
        )

        return BalanceResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            original_counts={str(k): v for k, v in result["original_counts"].items()},
            new_counts={str(k): v for k, v in result["new_counts"].items()},
            message=result.get("message", "Dataset balanced successfully"),
            summary=result.get("summary", "Balancing completed"),
            trace=result.get("trace", [])
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "balancing"}
