from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import TrainRequest, TrainResponse, PredictRequest, PredictResponse
from ..core.service import ModelingService
import pandas as pd

router = APIRouter(prefix="/v1", tags=["modeling"])

def get_service():
    return ModelingService()

@router.post("/train", response_model=TrainResponse)
async def train_model(
    request: TrainRequest,
    service: ModelingService = Depends(get_service)
):
    """Train a predictive model"""
    try:
        result = service.train_model(
            dataset_id=request.dataset_id,
            target_column=request.target_column,
            task_type=request.task_type,
            model_type=request.model_type,
            config=request.config
        )
        return TrainResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/predict", response_model=PredictResponse)
async def predict_model(
    request: PredictRequest,
    service: ModelingService = Depends(get_service)
):
    """Make predictions on new data"""
    try:
        # Convert list of dicts to DataFrame
        df = pd.DataFrame(request.data)
        predictions = service.predict(request.model_id, df)
        return PredictResponse(predictions=predictions.tolist())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "modeling"}
