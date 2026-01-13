"""FastAPI routes for Column LLM Adder"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from ..models.schemas import AddColumnRequest, AddColumnResponse
from ..core.service import ColumnLLMService

from ..core.tool_agent import ColumnLLMToolAgent

router = APIRouter(prefix="/v1", tags=["column-llm"])

def get_service():
    return ColumnLLMService()

@router.post("/columns", response_model=AddColumnResponse)
async def add_column_endpoint(
    request: AddColumnRequest,
    service: ColumnLLMService = Depends(get_service)
):
    """Generate a new column with intelligent parameter selection"""
    try:
        # Tool agent decides parameters
        agent = ColumnLLMToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.new_column_name,
            request.user_specification
        )
        
        request.column_type = request.column_type or decision.get("column_type", "text")
        
        new_id = service.add_column(request)
        return AddColumnResponse(
            dataset_id=new_id,
            message=f"Column '{request.new_column_name}' added successfully"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "column-llm-adder"}
