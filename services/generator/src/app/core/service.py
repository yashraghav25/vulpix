"""Core business logic for Generator Service"""
import os
import sys
import uuid
import logging
import traceback
from datetime import datetime
from pathlib import Path
import pandas as pd
import joblib

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage
import genuity

from ..models.schemas import GeneratorMetadata, TrainRequest

logger = logging.getLogger(__name__)

class GeneratorService:
    """Service for training and sampling generative models"""
    
    def __init__(self):
        self.storage = get_storage()
        self._activate_license()

    def _activate_license(self):
        key = os.getenv("GENUITY_LICENSE_KEY")
        if key:
            try:
                genuity.activate_license(key)
            except Exception as e:
                logger.warning(f"Genuity license activation failed: {e}")

    def _save_metadata(self, metadata: GeneratorMetadata):
        """Persist generator metadata to storage"""
        self.storage.save_json(
            metadata.dict(), 
            f"generators/{metadata.generator_id}/metadata.json"
        )
    
    def get_metadata(self, generator_id: str) -> GeneratorMetadata:
        """Retrieve generator metadata"""
        try:
            data = self.storage.load_json(f"generators/{generator_id}/metadata.json")
            return GeneratorMetadata(**data)
        except Exception:
            raise ValueError(f"Generator {generator_id} not found")

    def train_model_task(self, request: TrainRequest, generator_id: str):
        """Background task to train model"""
        logger.info(f"Starting training for generator {generator_id}")
        
        # 1. Update status to running
        metadata = self.get_metadata(generator_id)
        metadata.status = "running"
        self._save_metadata(metadata)
        
        try:
            # 2. Load data
            logger.info(f"Loading dataset {request.dataset_id}")
            df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.csv")
            
            # 3. Initialize model
            from genuity.core_generator.ctgan import CTGANAPI
            from genuity.core_generator.tabudiff import TabuDiffBasicAPI # Assuming based on previous work
            # For others, we assume similar or keep as failing placeholder if not verified
            
            # 3. Initialize model
            model = None
            if request.model_type.lower() == "ctgan":
                model = CTGANAPI() # Config can be passed if needed
            elif request.model_type.lower() == "copula":
                model = genuity.CopulaAPI()
            elif request.model_type.lower() == "tvae":
                from genuity.core_generator.tvae import TVAE
                model = TVAE() # Assuming similar signature
            elif request.model_type.lower() == "tabudiff":
                model = TabuDiffBasicAPI(config=config)
            elif request.model_type.lower() == "masked_predictor":
                model = genuity.MaskedPredictor(verbose=True)
            else:
                raise ValueError(f"Unknown model type: {request.model_type}")
            
            # 4. Fit model
            logger.info(f"Fitting {request.model_type} model...")
            
            if request.model_type.lower() == "ctgan":
                # Infer categorical columns
                categorical_cols = [col for col in df.columns if not pd.api.types.is_numeric_dtype(df[col])]
                model.fit(
                    train_data=df,
                    categorical_cols=categorical_cols,
                    epochs=request.epochs or 100,
                    batch_size=request.batch_size or 500
                )
            elif request.model_type.lower() == "tabudiff":
                # TabuDiff uses different fit signature probably
                model.fit_dataframe(df) # Logic from BalancingService
            else:
                # Fallback for others (might fail if signature differs)
                model.fit(df)
            
            # 5. Save model artifacts
            import tempfile
            import tempfile
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix='.pkl', delete=False) as tmp:
                    joblib.dump(model, tmp.name)
                    tmp_path = tmp.name
                
                # File is closed here
                self.storage.save_file(tmp_path, f"generators/{generator_id}/model.pkl")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            
            # 6. Update status to ready
            metadata.status = "ready"
            self._save_metadata(metadata)
            logger.info(f"Training completed for {generator_id}")
            
        except Exception as e:
            logger.error(f"Training failed: {traceback.format_exc()}")
            metadata.status = "failed"
            metadata.error = str(e)
            self._save_metadata(metadata)

    def start_training(self, request: TrainRequest) -> str:
        """Initialize training job and return ID"""
        generator_id = str(uuid.uuid4())
        
        # Create initial metadata
        metadata = GeneratorMetadata(
            generator_id=generator_id,
            dataset_id=request.dataset_id,
            model_type=request.model_type,
            status="pending",
            created_at=datetime.utcnow()
        )
        self._save_metadata(metadata)
        
        return generator_id

        return dataset_id
        
    def _register_with_catalog(self, dataset_id: str, df: pd.DataFrame, source: str):
        """Helper to register dataset with catalog"""
        try:
            import requests
            catalog_url = os.getenv("CATALOG_URL", "http://catalog:8008/v1/datasets")
            
            # Construct metadata payload (simplified)
            # In real system, we might want to infer schema properly via ingestion service
            # But here we do a quick registration
            
            columns = []
            for col in df.columns:
                stats = {}
                # Basic stats
                if pd.api.types.is_numeric_dtype(df[col]):
                    stats = {"mean": float(df[col].mean())}
                
                columns.append({
                    "name": col,
                    "dtype": str(df[col].dtype),
                    "is_pii": False,
                    "stats": stats
                })
            
            payload = {
                "id": dataset_id,
                "name": f"Generated Sample - {source}",
                "description": f"Synthetic data generated from model {source}",
                "modality": "TABULAR",
                "row_count": len(df),
                "column_count": len(df.columns),
                "size_bytes": int(df.memory_usage(deep=True).sum()),
                "provenance": {"source": "generator", "model_id": source},
                "columns": columns,
                "tags": [{"key": "type", "value": "synthetic"}]
            }
            
            requests.post(catalog_url, json=payload, timeout=5)
            
        except Exception as e:
            logger.warning(f"Failed to register generated dataset with catalog: {e}")

    def sample(self, generator_id: str, num_rows: int) -> str:
        """Sample from a trained generator"""
        # Check status
        meta = self.get_metadata(generator_id)
        if meta.status != "ready":
             raise ValueError(f"Generator is not ready. Status: {meta.status}")
        
        # Load model
        import tempfile
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix='.pkl', delete=False) as tmp:
                self.storage.load_file(f"generators/{generator_id}/model.pkl", tmp.name)
                tmp_path = tmp.name
            # File is closed here
            
            model = joblib.load(tmp_path)
            
        finally:
             if tmp_path and os.path.exists(tmp_path):
                 os.unlink(tmp_path)
            
        # Generate
        df_new = model.sample(num_rows)
        
        # Save as new dataset
        dataset_id = str(uuid.uuid4())
        self.storage.save_dataframe(df_new, f"datasets/{dataset_id}/data.csv")
        
        # Register with Catalog
        self._register_with_catalog(dataset_id, df_new, generator_id)
        
        return dataset_id
