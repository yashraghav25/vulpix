"""FastAPI routes for Column LLM Adder - Synced with Orchestrator"""
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import AddColumnRequest, AddColumnResponse
from ..core.service import ColumnLLMService
from ..core.tool_agent import ColumnLLMToolAgent
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["column-llm"])


def get_service():
    return ColumnLLMService()


@router.post("/add-column", response_model=AddColumnResponse)
async def add_column_endpoint(
    request: AddColumnRequest,
    service: ColumnLLMService = Depends(get_service)
):
    """
    Add a new LLM-generated TEXT column to a dataset.
    
    FREE TIER: First 5 rows get LLM-generated text.
    REMAINING ROWS: Placeholder text (upgrade to Premium for full generation).
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For GCS upload path
    - user_specification: Natural language describing the column to add
    
    Returns dataset_id AND dataset_url for orchestrator parsing.
    """
    try:
        # Tool agent analyzes to get column name and context columns
        agent = ColumnLLMToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Merge with request overrides
        new_column_name = request.new_column_name or decision.get("new_column_name")
        context_columns = request.context_columns or decision.get("context_columns")
        
        result = service.add_column(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            user_specification=request.user_specification,
            new_column_name=new_column_name,
            context_columns=context_columns
        )
        
        return AddColumnResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            column_added=result["column_added"],
            rows_generated=result["rows_generated"],
            message=result["message"],
            summary=result["summary"],
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return input dataset unchanged
        logger.error(f"Column addition failed catastrophically: {e}")
        return AddColumnResponse(
            dataset_id="input-passthrough",
            dataset_url=request.dataset_url,
            column_added="(none - failed)",
            rows_generated=0,
            message=f"Column addition failed. Original dataset returned.",
            summary=f"Service error ({str(e)[:100]}). Original data unchanged.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "column-llm-adder"}
