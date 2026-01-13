"""FastAPI routes for Composer Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ComposeRequest, ComposeResponse
from ..core.service import ComposerService

from ..core.tool_agent import ComposerToolAgent
from ..models.schemas import JoinOperation, ConcatOperation

router = APIRouter(prefix="/v1", tags=["composer"])

def get_service():
    return ComposerService()

@router.post("/compose", response_model=ComposeResponse)
async def compose_datasets(
    request: ComposeRequest,
    service: ComposerService = Depends(get_service)
):
    """Combine datasets with intelligent operation selection"""
    try:
        # Tool agent decides operation
        agent = ComposerToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_ids,
            request.user_specification
        )
        
        request.operation_type = request.operation_type or decision.get("operation_type", "concat")
        
        if request.operation_type == "join" and not request.join_config:
            jc = decision.get("join_config", {})
            if jc:
                request.join_config = JoinOperation(
                    left_dataset_id=request.dataset_ids[0],
                    right_dataset_id=request.dataset_ids[1],
                    how=jc.get("how", "inner"),
                    on=jc.get("on")[0] if isinstance(jc.get("on"), list) and jc.get("on") else jc.get("on")
                )
        elif request.operation_type == "concat" and not request.concat_config:
            cc = decision.get("concat_config", {})
            request.concat_config = ConcatOperation(
                dataset_ids=request.dataset_ids,
                axis=cc.get("axis", 0)
            )

        new_id = service.compose(request)
        return ComposeResponse(
            dataset_id=new_id,
            message="Composition successful"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "composer"}
