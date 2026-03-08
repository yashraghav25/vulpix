"""FastAPI routes for SQL Service"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import SQLRequest, SQLResponse
from ..core.service import SQLService

router = APIRouter(prefix="/v1", tags=["sql"])
logger = logging.getLogger(__name__)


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
        logger.error(f"SQL query failed: {e}")
        return SQLResponse(
            summary=f"SQL query failed ({str(e)[:100]}). Could not execute query.",
            columns=[],
            rows=[],
            row_count=0,
            query_executed="FAILED",
            dataset_id="query-failed",
            dataset_url=request.dataset_url,
            trace=[f"FATAL_ERROR: {e}", "Fallback: No results returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "sql-service"}
