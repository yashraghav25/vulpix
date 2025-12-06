from fastapi import APIRouter, HTTPException
from app.models.schemas import InputSchema, OutputSchema
from app.core.service import process_request

router = APIRouter()

@router.post("/execute", response_model=OutputSchema)
async def execute(payload: InputSchema):
    try:
        result = process_request(payload)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
