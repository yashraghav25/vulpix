"""FastAPI routes for Generator Service"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from ..models.schemas import TrainRequest, TrainResponse, SampleRequest, SampleResponse, GeneratorMetadata
from ..core.service import GeneratorService

from ..core.tool_agent import GeneratorToolAgent

router = APIRouter(prefix="/v1", tags=["generator"])

def get_service():
    return GeneratorService()

@router.post("/train", response_model=TrainResponse)
async def train_generator(
    request: TrainRequest, 
    background_tasks: BackgroundTasks,
    service: GeneratorService = Depends(get_service)
):
    """Start a generator training job with intelligent parameter selection"""
    try:
        # Tool agent analyzes and decides
        agent = GeneratorToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.user_specification
        )

        # Merge decision with request (request can override)
        request.model_type = request.model_type or decision["model_type"]
        request.epochs = request.epochs or decision["epochs"]
        request.batch_size = request.batch_size or decision["batch_size"]

        gen_id = service.start_training(request)
        # Launch background task
        background_tasks.add_task(service.train_model_task, request, gen_id)
        
        return TrainResponse(
            generator_id=gen_id,
            status="pending",
            message=f"Training started with {request.model_type} ({request.epochs} epochs)"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sample", response_model=SampleResponse)
async def sample_generator(
    request: SampleRequest,
    service: GeneratorService = Depends(get_service)
):
    """Sample from a trained generator with intelligent row count"""
    try:
        # For sampling, we use the agent but it's simpler (mostly just parsing num_rows)
        # We can repurpose analyze_and_decide or just parse here if simple enough.
        # But let's use the agent's decision logic for consistency.
        agent = GeneratorToolAgent()
        # We need a dummy dataset id here or update analyze_and_decide to be more flexible.
        # Actually, let's just parse num_rows if missing.
        num_rows = request.num_rows
        if not num_rows:
             # Just use a very basic prompt for sampling
             prompt = f"Extract the number of rows to generate from this request: '{request.user_specification}'. Return JSON: {{'num_rows': int}}. Default if not found: 1000."
             decision = agent.get_decision(prompt)
             num_rows = decision.get("num_rows", 1000)

        dataset_id = service.sample(request.generator_id, num_rows)
        return SampleResponse(
            dataset_id=dataset_id,
            message=f"Generated {num_rows} rows successfully"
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
@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "generator"}
