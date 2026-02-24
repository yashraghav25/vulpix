from fastapi import APIRouter, HTTPException
import logging
from src.app.models.schemas import ProcessRequest
from src.app.core.service import CodeboxService

router = APIRouter()
logger = logging.getLogger(__name__)

service = CodeboxService()

@router.post("/process")
def process_codebox(request: ProcessRequest):
    logger.info(f"Received codebox request for dataset: {request.dataset_url}")
    result = service.process(request)
    
    if "error" in result:
        logger.error(f"Codebox process failed: {result['error']}")
        # Don't throw HTTPException, return gracefully so the orchestrator can see the error
        return result
        
    return result
