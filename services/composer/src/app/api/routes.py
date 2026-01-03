"""FastAPI routes for Composer Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ComposeRequest, ComposeResponse
from ..core.service import ComposerService

router = APIRouter(prefix="/v1", tags=["composer"])

def get_service():
    return ComposerService()

@router.post("/compose", response_model=ComposeResponse)
async def compose_datasets(
    request: ComposeRequest,
    service: ComposerService = Depends(get_service)
):
    """Combine datasets via Join or Concat"""
    try:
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
