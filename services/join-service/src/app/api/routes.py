"""FastAPI routes for Join Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import JoinRequest, JoinResponse
from ..core.service import JoinService

router = APIRouter(prefix="/v1", tags=["join"])


def get_service():
    return JoinService()


@router.post("/join", response_model=JoinResponse)
async def join_datasets(
    request: JoinRequest,
    service: JoinService = Depends(get_service)
):
    """
    Join 2-3 datasets on common columns.
    LLM determines join keys and join type from user_specification.
    Uploads joined result to Data Service.
    """
    try:
        result = service.join(
            dataset_urls=request.dataset_urls,
            user_id=request.user_id,
            user_specification=request.user_specification,
        )
        return JoinResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "join-service"}
