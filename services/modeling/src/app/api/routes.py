"""FastAPI routes for Modeling Service - Synced with Orchestrator"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import TrainRequest, TrainResponse, PredictRequest, PredictResponse
from ..core.service import ModelingService
from ..core.tool_agent import ModelingToolAgent

router = APIRouter(prefix="/v1", tags=["modeling"])
logger = logging.getLogger(__name__)


def get_service():
    return ModelingService()


@router.post("/train", response_model=TrainResponse)
async def train_model(
    request: TrainRequest,
    service: ModelingService = Depends(get_service)
):
    """
    Train a predictive model (classification or regression).
    
    Downloads from GCS URL, trains model, uploads to Data Service /upload-artifact.
    """
    try:
        # Tool agent analyzes dataset and decides parameters
        agent = ModelingToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_url,
            request.user_specification
        )
        
        # Merge with request overrides
        target_column = request.target_column or decision.get("target_column")
        task_type = request.task_type or decision.get("task_type", "classification")
        model_type = request.model_type or decision.get("model_type", "xgboost")
        
        if not target_column:
            raise ValueError("Could not infer target column. Please specify in user_specification.")
        
        result = service.train_model(
            dataset_url=request.dataset_url,
            user_id=request.user_id,
            target_column=target_column,
            task_type=task_type,
            model_type=model_type,
            config=request.config
        )
        
        return TrainResponse(
            model_id=result["model_id"],
            model_url=result["model_url"],
            metrics=result["metrics"],
            task_type=result["task_type"],
            model_type=result["model_type"],
            target_column=result["target_column"],
            message=result["message"],
            summary=result.get("summary", "Model training completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return error context so workflow continues
        logger.error(f"Model training failed: {e}")
        return TrainResponse(
            model_id="training-failed",
            model_url="",
            metrics={},
            task_type="unknown",
            model_type="failed",
            target_column="unknown",
            message=f"Model training failed. No model produced.",
            summary=f"Service error ({str(e)[:100]}). Model training could not complete.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: No model artifact created"]
        )


@router.post("/predict", response_model=PredictResponse)
async def predict_with_model(
    request: PredictRequest,
    service: ModelingService = Depends(get_service)
):
    """
    Make predictions on new data using a trained model.
    
    Downloads data from GCS URL, predicts, uploads results to Data Service /upload.
    
    Args via request body:
    - model_id: ID of trained model (from previous train step)
    - dataset_url: GCS signed URL for data to predict on
    - user_id: For GCS upload path
    
    Returns dataset_id AND dataset_url for orchestrator parsing.
    """
    try:
        result = service.predict(
            model_id=request.model_id,
            dataset_url=request.dataset_url,
            user_id=request.user_id
        )
        
        return PredictResponse(
            dataset_id=result["dataset_id"],
            dataset_url=result["dataset_url"],
            rows_predicted=result["rows_predicted"],
            message=result["message"],
            summary=result.get("summary", "Predictions completed"),
            trace=result.get("trace", [])
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # GRACEFUL FALLBACK: Return input dataset unchanged
        # Note: Predictions won't be added, but workflow continues
        logger.error(f"Prediction failed catastrophically: {e}")
        return PredictResponse(
            dataset_id="input-passthrough",
            dataset_url=request.dataset_url,
            rows_predicted=0,
            message=f"Prediction failed. Original dataset returned without predictions.",
            summary=f"Service error ({str(e)[:100]}). Original data unchanged.",
            trace=[f"FATAL_ERROR: {e}", "Fallback: Input data returned"]
        )


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "modeling"}
