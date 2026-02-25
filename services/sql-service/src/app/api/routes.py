"""FastAPI routes for SQL Service"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import SQLRequest, SQLResponse
from ..core.service import SQLService

router = APIRouter(prefix="/v1", tags=["sql"])


def get_service():
    return SQLService()


@router.post("/query", response_model=SQLResponse)
async def query_dataset(
    request: SQLRequest,
    service: SQLService = Depends(get_service)
):
    """
    Execute a natural-language query against a dataset.

    Downloads CSV from GCS URL, loads into DuckDB, uses LLM to translate
    user_specification into SQL, executes with safety checks.
    """
    try:
        result = service.query(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            user_specification=request.user_specification
        )
        return SQLResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "sql-service"}
