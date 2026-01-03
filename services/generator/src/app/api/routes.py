"""FastAPI routes for Generator Service"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from ..models.schemas import TrainRequest, TrainResponse, SampleRequest, SampleResponse, GeneratorMetadata
from ..core.service import GeneratorService

router = APIRouter(prefix="/v1", tags=["generator"])

def get_service():
    return GeneratorService()

@router.post("/train", response_model=TrainResponse)
async def train_generator(
    request: TrainRequest, 
    background_tasks: BackgroundTasks,
    service: GeneratorService = Depends(get_service)
):
    """Start a generator training job"""
    try:
        gen_id = service.start_training(request)
        # Launch background task
        background_tasks.add_task(service.train_model_task, request, gen_id)
        
        return TrainResponse(
            generator_id=gen_id,
            status="pending",
            message="Training started in background"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sample", response_model=SampleResponse)
async def sample_generator(
    request: SampleRequest,
    service: GeneratorService = Depends(get_service)
):
    """Sample from a trained generator"""
    try:
        dataset_id = service.sample(request.generator_id, request.num_rows)
        return SampleResponse(
            dataset_id=dataset_id,
            message=f"Generated {request.num_rows} rows successfully"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/generators/{generator_id}", response_model=GeneratorMetadata)
async def get_generator_status(
    generator_id: str,
    service: GeneratorService = Depends(get_service)
):
    """Check training status"""
    try:
        return service.get_metadata(generator_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Generator not found")
