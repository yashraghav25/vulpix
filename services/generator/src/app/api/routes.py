"""FastAPI routes for Generator Service - Synced with Orchestrator"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from ..models.schemas import (
    TrainRequest, TrainResponse,
    SampleRequest, SampleResponse,
    GeneratorStatusRequest, GeneratorStatusResponse
)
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
    """
    Start a generator training job.
    
    Args via request body:
    - dataset_url: GCS signed URL to download data
    - user_id: For tracking
    - user_specification: Natural language request
    
    Returns generator_id immediately, training runs in background.
    """
    try:
        # Tool agent analyzes dataset and decides hyperparameters
        agent = GeneratorToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )

        # Merge decision with request (request overrides if specified)
        model_type = request.model_type or decision.get("model_type", "ctgan")
        epochs = request.epochs or decision.get("epochs", 500)
        batch_size = request.batch_size or decision.get("batch_size", 500)

        # Start training
        generator_id = service.start_training(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            model_type=model_type,
            epochs=epochs,
            batch_size=batch_size
        )
        
        # Launch background training task
        background_tasks.add_task(service.train_model, generator_id)
        
        return TrainResponse(
            generator_id=generator_id,
            status="pending",
            message=f"Training started with {model_type} ({epochs} epochs)",
            summary=f"Generator training initiated using {model_type}",
            trace=[f"Model: {model_type}", f"Epochs: {epochs}", f"Batch: {batch_size}"]
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sample", response_model=SampleResponse)
async def sample_generator(
    request: SampleRequest,
    service: GeneratorService = Depends(get_service)
):
    """
    Sample from a trained generator.
    
    Args via request body:
    - generator_id: ID of trained generator
    - user_id: For GCS upload path
    - user_specification: Natural language (to extract num_rows)
    
    Returns dataset_id AND dataset_url for orchestrator to track.
    """
    try:
        # Determine num_rows
        num_rows = request.num_rows
        if not num_rows:
            agent = GeneratorToolAgent()
            decision = agent.get_decision(
                f"Extract num_rows from: '{request.user_specification}'. "
                f"Return JSON: {{\"num_rows\": int}}. Default: 1000."
            )
            num_rows = decision.get("num_rows", 1000)

        result = service.sample(
            generator_id=request.generator_id,
            user_id=request.user_id,
            num_rows=num_rows
        )
        
        return SampleResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            rows_generated=result["row_count"],
            message=result["message"],
            summary=result.get("summary", "Sampling completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # NOTE: Generator/sample creates NEW data, so there's no "input dataset" to return
        # Best we can do is return an error with helpful context
        logger.error(f"Generator sampling failed catastrophically: {e}")
        # Return 400 instead of 500 to indicate the operation couldn't complete
        raise HTTPException(
            status_code=400, 
            detail=f"Generator sampling failed: {str(e)[:200]}. Please check generator status or retrain."
        )


@router.get("/generators/{generator_id}", response_model=GeneratorStatusResponse)
async def get_generator_status(
    generator_id: str,
    service: GeneratorService = Depends(get_service)
):
    """Check training status of a generator"""
    try:
        result = service.get_status(generator_id)
        return GeneratorStatusResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "generator"}
