"""Core business logic for Generator Service - Synced with Data Service"""
import os
import io
import uuid
import logging
import tempfile
import requests
import pandas as pd
import joblib
from datetime import datetime
from typing import Dict, Any, Optional

import genuity

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# Local storage for generator metadata and models (in-memory for now, can be Redis/DB)
_generators: Dict[str, Dict[str, Any]] = {}
_models: Dict[str, Any] = {}


class GeneratorService:
    """Service for training and sampling generative models - uses GCS URLs"""
    
    def __init__(self):
        self._activate_license()

    def _activate_license(self):
        key = os.getenv("GENUITY_LICENSE_KEY")
        if key:
            try:
                genuity.activate_license(key)
            except Exception as e:
                logger.warning(f"Genuity license activation failed: {e}")

    def start_training(
        self,
        dataset_url: str,
        user_id: str,
        model_type: str = "ctgan",
        epochs: int = 100,
        batch_size: int = 500
    ) -> str:
        """Initialize training job and return generator_id"""
        generator_id = str(uuid.uuid4())
        
        # Store metadata
        _generators[generator_id] = {
            "generator_id": generator_id,
            "dataset_url": dataset_url,
            "user_id": user_id,
            "model_type": model_type,
            "epochs": epochs,
            "batch_size": batch_size,
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
            "error": None
        }
        
        return generator_id

    def train_model(self, generator_id: str) -> None:
        """Train the generative model (called as background task)"""
        meta = _generators.get(generator_id)
        if not meta:
            raise ValueError(f"Generator {generator_id} not found")
        
        try:
            # Update status
            meta["status"] = "running"
            
            # 1. Download dataset from GCS URL
            logger.info(f"Downloading dataset for generator {generator_id}")
            response = requests.get(meta["dataset_url"], timeout=120)
            response.raise_for_status()
            df = pd.read_csv(io.StringIO(response.text))
            
            logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
            
            # 2. Initialize model based on type
            model_type = meta["model_type"].lower()
            model = None
            
            if model_type == "ctgan":
                from genuity.core_generator.ctgan import CTGANAPI
                model = CTGANAPI()
            elif model_type == "tvae":
                from genuity.core_generator.tvae import TVAEAPI
                model = TVAEAPI()
            elif model_type == "copula":
                from genuity.core_generator.copula import CopulaAPI
                model = CopulaAPI()
            elif model_type == "tabudiff":
                from genuity.core_generator.tabudiff import TabuDiffBasicAPI
                model = TabuDiffBasicAPI()
            else:
                raise ValueError(f"Unknown model type: {model_type}")
            
            # 3. Fit model
            logger.info(f"Training {model_type} model with {meta['epochs']} epochs...")
            
            # Infer categorical columns
            categorical_cols = [col for col in df.columns if not pd.api.types.is_numeric_dtype(df[col])]
            
            if model_type == "ctgan":
                model.fit(
                    train_data=df,
                    categorical_cols=categorical_cols,
                    epochs=meta["epochs"],
                    batch_size=meta["batch_size"]
                )
            elif model_type == "tabudiff":
                model.fit_dataframe(df, verbose=False)
            else:
                model.fit(df)
            
            # 4. Store model in memory
            _models[generator_id] = model
            
            # 5. Update status
            meta["status"] = "ready"
            logger.info(f"Training completed for generator {generator_id}")
            
        except Exception as e:
            logger.error(f"Training failed for {generator_id}: {e}")
            meta["status"] = "failed"
            meta["error"] = str(e)

    def get_status(self, generator_id: str) -> Dict[str, Any]:
        """Get generator status"""
        meta = _generators.get(generator_id)
        if not meta:
            raise ValueError(f"Generator {generator_id} not found")
        
        return {
            "generator_id": meta["generator_id"],
            "status": meta["status"],
            "model_type": meta.get("model_type"),
            "error": meta.get("error"),
            "created_at": meta.get("created_at")
        }

    def sample(
        self,
        generator_id: str,
        user_id: str,
        num_rows: int = 1000
    ) -> Dict[str, Any]:
        """
        Sample from a trained generator and upload to Data Service.
        Returns dataset_id and dataset_url for orchestrator.
        """
        meta = _generators.get(generator_id)
        if not meta:
            raise ValueError(f"Generator {generator_id} not found")
        
        if meta["status"] != "ready":
            raise ValueError(f"Generator is not ready. Status: {meta['status']}")
        
        model = _models.get(generator_id)
        if not model:
            raise ValueError(f"Model for generator {generator_id} not loaded")
        
        # 1. Generate synthetic data
        logger.info(f"Generating {num_rows} synthetic rows from generator {generator_id}")
        synthetic_df = model.sample(num_rows)
        
        # 2. Upload to Data Service
        csv_data = synthetic_df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"synthetic_{meta['model_type']}_{num_rows}rows.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded synthetic dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "row_count": num_rows,
                "message": f"Generated {num_rows} synthetic rows using {meta['model_type']}"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload synthetic data: {e}")
            raise ValueError(f"Failed to upload synthetic data: {e}")
