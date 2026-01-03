from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ExtendRequest, ExtendResponse
from ..core.service import RowExtensionService

router = APIRouter(prefix="/v1", tags=["extension"])

def get_service():
    return RowExtensionService()

@router.post("/extend", response_model=ExtendResponse)
async def extend_dataset(
    request: ExtendRequest,
    service: RowExtensionService = Depends(get_service)
):
    """Extend dataset size"""
    try:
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
