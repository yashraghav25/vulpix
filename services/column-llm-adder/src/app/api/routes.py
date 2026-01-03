"""FastAPI routes for Column LLM Adder"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from ..models.schemas import AddColumnRequest, AddColumnResponse
from ..core.service import ColumnLLMService

router = APIRouter(prefix="/v1", tags=["column-llm"])

def get_service():
    return ColumnLLMService()

@router.post("/add_column", response_model=AddColumnResponse)
async def add_column_endpoint(
    request: AddColumnRequest,
    service: ColumnLLMService = Depends(get_service)
):
    """Generate a new column based on LLM inference"""
    try:
        # Note: This is synchronous/blocking for MVP simplicity. 
        # For large datasets, this MUST be async (BackgroundTasks).
        # We'll calculate 'small' datasets inline, reject large ones? 
        # For now, just run it. 
        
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
