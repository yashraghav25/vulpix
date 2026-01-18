"""Modeling Service - Synced with Data Service"""
import os
import io
import logging
import tempfile
import pickle
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    mean_squared_error, mean_absolute_error, r2_score
)
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
import xgboost as xgb
import lightgbm as lgb

logger = logging.getLogger(__name__)

# Data Service URL for uploading artifacts/datasets
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# In-memory model storage (for prediction - models are also saved as artifacts)
MODEL_CACHE = {}


class ModelingService:
    """AutoML model training - uses GCS URLs and Data Service"""
    
    TASK_TYPES = ['classification', 'regression']
    
    CLASSIFICATION_MODELS = {
        'xgboost': xgb.XGBClassifier,
        'random_forest': RandomForestClassifier,
        'lightgbm': lgb.LGBMClassifier,
        'logistic_regression': LogisticRegression
    }
    
    REGRESSION_MODELS = {
        'xgboost': xgb.XGBRegressor,
        'random_forest': RandomForestRegressor,
        'lightgbm': lgb.LGBMRegressor,
        'linear_regression': LinearRegression
    }
    
    def __init__(self):
        pass

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def train_model(
        self,
        dataset_url: str,
        user_id: str,
        target_column: str,
        task_type: str = 'classification',
        model_type: str = 'xgboost',
        config: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Train ML model on dataset.
        Downloads from GCS URL, trains model, uploads to Data Service.
        
        Returns model_id and model_url for orchestrator.
        """
        if task_type not in self.TASK_TYPES:
            raise ValueError(f"Invalid task_type: {task_type}")
        
        config = config or {}
        
        # 1. Download dataset
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
        
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found. Available: {list(df.columns)}")
        
        # 2. Prepare features and target
        X = df.drop(columns=[target_column])
        y = df[target_column]
        
        # Handle categorical features (one-hot encode)
        X_encoded = pd.get_dummies(X, drop_first=True)
        
        # 3. Split data
        test_size = config.get('test_size', 0.2)
        X_train, X_test, y_train, y_test = train_test_split(
            X_encoded, y, test_size=test_size, random_state=42
        )
        
        # 4. Get model class
        if task_type == 'classification':
            model_class = self.CLASSIFICATION_MODELS.get(model_type)
        else:
            model_class = self.REGRESSION_MODELS.get(model_type)
        
        if model_class is None:
            raise ValueError(f"Unknown model_type: {model_type}")
        
        # 5. Train model
        logger.info(f"Training {model_type} for {task_type}...")
        model_params = config.get('model_params', {})
        model = model_class(**model_params)
        model.fit(X_train, y_train)
        
        # 6. Evaluate
        y_pred = model.predict(X_test)
        
        if task_type == 'classification':
            metrics = self._compute_classification_metrics(y_test, y_pred, model, X_test)
        else:
            metrics = self._compute_regression_metrics(y_test, y_pred)
        
        # Cross-validation
        cv_scores = cross_val_score(model, X_encoded, y, cv=min(5, len(df)))
        metrics['cv_mean'] = float(cv_scores.mean())
        
        logger.info(f"Model metrics: {metrics}")
        
        # 7. Save model and upload to Data Service
        model_data = {
            'model': model,
            'feature_names': X_encoded.columns.tolist(),
            'target_column': target_column,
            'task_type': task_type
        }
        
        result = self._upload_model(model_data, user_id, model_type)
        
        # Cache model for predictions
        MODEL_CACHE[result["model_id"]] = model_data
        
        return {
            "model_id": result["model_id"],
            "model_url": result["model_url"],
            "metrics": metrics,
            "task_type": task_type,
            "model_type": model_type,
            "target_column": target_column,
            "message": f"Trained {model_type} for {task_type}. Accuracy/R2: {metrics.get('accuracy', metrics.get('r2', 'N/A')):.4f}"
        }

    def predict(
        self,
        model_id: str,
        dataset_url: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Make predictions on new data using trained model.
        Downloads data from GCS, predicts, uploads results to Data Service.
        
        Returns dataset_id and dataset_url for orchestrator.
        """
        # 1. Get model from cache
        if model_id not in MODEL_CACHE:
            raise ValueError(f"Model {model_id} not found. Train a model first.")
        
        model_data = MODEL_CACHE[model_id]
        model = model_data['model']
        feature_names = model_data['feature_names']
        target_column = model_data['target_column']
        
        # 2. Download dataset
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset for prediction: {len(df)} rows")
        
        # 3. Prepare features (same encoding as training)
        df_encoded = pd.get_dummies(df, drop_first=True)
        
        # Ensure same features as training
        for col in feature_names:
            if col not in df_encoded.columns:
                df_encoded[col] = 0
        
        # Keep only training features (in order)
        X = df_encoded[[c for c in feature_names if c in df_encoded.columns]]
        
        # 4. Make predictions
        predictions = model.predict(X)
        
        # 5. Add predictions to original dataframe
        df[f'{target_column}_predicted'] = predictions
        
        # 6. Upload to Data Service
        return self._upload_predictions(df, user_id, len(predictions))

    def _compute_classification_metrics(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        model,
        X_test: pd.DataFrame
    ) -> Dict[str, Any]:
        """Compute classification metrics"""
        metrics = {
            'accuracy': float(accuracy_score(y_true, y_pred)),
            'precision': float(precision_score(y_true, y_pred, average='weighted', zero_division=0)),
            'recall': float(recall_score(y_true, y_pred, average='weighted', zero_division=0)),
            'f1_score': float(f1_score(y_true, y_pred, average='weighted', zero_division=0))
        }
        
        # ROC-AUC for binary classification
        if len(np.unique(y_true)) == 2 and hasattr(model, 'predict_proba'):
            try:
                y_proba = model.predict_proba(X_test)[:, 1]
                metrics['roc_auc'] = float(roc_auc_score(y_true, y_proba))
            except:
                pass
        
        return metrics

    def _compute_regression_metrics(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray
    ) -> Dict[str, Any]:
        """Compute regression metrics"""
        mse = mean_squared_error(y_true, y_pred)
        return {
            'mse': float(mse),
            'rmse': float(np.sqrt(mse)),
            'mae': float(mean_absolute_error(y_true, y_pred)),
            'r2': float(r2_score(y_true, y_pred))
        }

    def _upload_model(
        self,
        model_data: Dict[str, Any],
        user_id: str,
        model_type: str
    ) -> Dict[str, Any]:
        """Upload trained model to Data Service as artifact"""
        # Serialize model to pickle
        with tempfile.NamedTemporaryFile(suffix='.pkl', delete=False) as tmp:
            pickle.dump(model_data, tmp)
            tmp_path = tmp.name
        
        try:
            with open(tmp_path, 'rb') as f:
                response = requests.post(
                    f"{DATA_SERVICE_URL}/upload-artifact",
                    data={
                        "user_id": user_id,
                        "artifact_type": "model"
                    },
                    files={
                        "file": (f"{model_type}_model.pkl", f, "application/octet-stream")
                    },
                    timeout=120
                )
            
            os.unlink(tmp_path)
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded model: {result['artifact_id']}")
            
            return {
                "model_id": result["artifact_id"],
                "model_url": result["artifact_url"]
            }
            
        except requests.exceptions.RequestException as e:
            os.unlink(tmp_path)
            logger.error(f"Failed to upload model: {e}")
            raise ValueError(f"Failed to upload model: {e}")

    def _upload_predictions(
        self,
        df: pd.DataFrame,
        user_id: str,
        rows_predicted: int
    ) -> Dict[str, Any]:
        """Upload predictions dataset to Data Service"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": "predictions_output.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded predictions dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "rows_predicted": rows_predicted,
                "message": f"Made predictions on {rows_predicted} rows"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload predictions: {e}")
            raise ValueError(f"Failed to upload predictions: {e}")
