"""FastAPI routes for Generator Service - Unified Generate Endpoint"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import GenerateRequest, GenerateResponse
from ..core.service import GeneratorService
from ..core.tool_agent import GeneratorToolAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["generator"])


def get_service():
    return GeneratorService()


@router.post("/generate", response_model=GenerateResponse)
async def generate_synthetic_data(
    request: GenerateRequest,
    service: GeneratorService = Depends(get_service)
):
    """
    Generate synthetic data in one call (train + sample combined).
    
    This endpoint trains a generator model on the provided dataset and
    generates synthetic rows in a single synchronous request.
    
    Models available:
    - CTGAN: Conditional Tabular GAN (default, best for mixed data)
    - TVAE: Tabular Variational Autoencoder (good for smaller datasets)
    - TabuDiff: Diffusion model (high quality, slower)
    - Copula: Gaussian Copula (fast, statistical approach)
    
    Auto-downgrades:
    - CTGAN → TVAE for datasets > 20k rows
    - TVAE → Copula for datasets > 50k rows
    
    Args via request body:
    - dataset_url: GCS signed URL to download real data
    - user_id: For GCS upload path
    - user_specification: Natural language - agent infers model type, rows, etc.
    - model_type: Optional override (ctgan, tvae, copula, tabudiff)
    - epochs: Optional override (default: 500)
    - batch_size: Optional override (default: 500)
    - num_rows: Number of synthetic rows to generate (default: 1000)
    
    Returns:
    - dataset_id: ID of the generated synthetic dataset
    - dataset_url: GCS URL for the synthetic dataset
    - rows_generated: Number of synthetic rows created
    - model_type: Which model was actually used
    - summary: Human-readable summary
    - trace: Execution trace for debugging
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
        num_rows = request.num_rows or decision.get("num_rows", 1000)

        # Execute unified generate (train + sample)
        result = service.generate(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            model_type=model_type,
            epochs=epochs,
            batch_size=batch_size,
            num_rows=num_rows
        )
        
        return GenerateResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            rows_generated=result["rows_generated"],
            model_type=result["model_type"],
            message=result["message"],
            summary=result.get("summary"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Generate failed: {e}")
        return GenerateResponse(
            dataset_id="generation-failed",
            dataset_url=request.dataset_url,
            rows_generated=0,
            model_type="failed",
            message=f"Synthetic data generation failed. Original dataset returned.",
            summary=f"Service error ({str(e)[:100]}). Workflow continues with original data.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "generator"}
