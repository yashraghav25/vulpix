"""FastAPI routes for Imputer Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import ImputeRequest, ImputeResponse
from ..core.service import ImputerService

router = APIRouter(prefix="/v1", tags=["imputer"])

def get_service():
    return ImputerService()

@router.post("/impute", response_model=ImputeResponse)
async def impute_dataset(
    request: ImputeRequest,
    service: ImputerService = Depends(get_service)
):
    """Impute missing values in a dataset"""
    try:
        result = service.impute_missing_values(request)
        return ImputeResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "imputer"}
