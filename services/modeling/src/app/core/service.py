"""AutoML modeling service"""
import os
import uuid
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
import boto3
import genuity
import pickle
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    mean_squared_error, mean_absolute_error, r2_score
)
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
import xgboost as xgb
import lightgbm as lgb


class ModelingService:
    """AutoML model training service"""
    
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
        """Initialize service"""
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if not license_key:
            raise ValueError("GENUITY_LICENSE_KEY not set")
        
        try:
            genuity.activate_license(license_key)
        except Exception as e:
            raise RuntimeError(f"Failed to activate Genuity: {e}")
        
        # S3 client
        self.s3_client = boto3.client(
            's3',
            endpoint_url=os.getenv('S3_ENDPOINT_URL', 'http://localhost:9000'),
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID', 'minioadmin'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY', 'minioadmin')
        )
        self.bucket_name = os.getenv('S3_BUCKET', 'genuity-data')
    
    def load_dataset(self, dataset_id: str) -> pd.DataFrame:
        """Load dataset from S3"""
        import io
        parquet_key = f"datasets/{dataset_id}/data.parquet"
        buffer = io.BytesIO()
        self.s3_client.download_fileobj(self.bucket_name, parquet_key, buffer)
        buffer.seek(0)
        return pd.read_parquet(buffer)
    
    def train_model(
        self,
        dataset_id: str,
        target_column: str,
        task_type: str = 'classification',
        model_type: str = 'xgboost',
        config: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Train ML model using genuity-preprocessed data
        
        Args:
            dataset_id: Dataset to train on
            target_column: Target column name
            task_type: 'classification' or 'regression'
            model_type: Model algorithm
            config: Model configuration
        
        Returns:
            Model metadata with metrics
        """
        if task_type not in self.TASK_TYPES:
            raise ValueError(f"Invalid task_type: {task_type}")
        
        config = config or {}
        
        # Load dataset
        df = self.load_dataset(dataset_id)
        
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found")
        
        # Separate features and target
        X = df.drop(columns=[target_column])
        y = df[target_column]
        
        # Handle categorical features (one-hot encode)
        X_encoded = pd.get_dummies(X, drop_first=True)
        
        # Split data
        test_size = config.get('test_size', 0.2)
        random_state = config.get('random_state', 42)
        X_train, X_test, y_train, y_test = train_test_split(
            X_encoded, y, test_size=test_size, random_state=random_state
        )
        
        # Get model class
        if task_type == 'classification':
            model_class = self.CLASSIFICATION_MODELS.get(model_type)
        else:
            model_class = self.REGRESSION_MODELS.get(model_type)
        
        if model_class is None:
            raise ValueError(f"Unknown model_type: {model_type} for {task_type}")
        
        # Train model
        model_params = config.get('model_params', {})
        model = model_class(**model_params)
        model.fit(X_train, y_train)
        
        # Evaluate
        y_pred = model.predict(X_test)
        
        if task_type == 'classification':
            metrics = self._compute_classification_metrics(y_test, y_pred, model, X_test)
        else:
            metrics = self._compute_regression_metrics(y_test, y_pred)
        
        # Cross-validation
        cv_folds = config.get('cv_folds', 5)
        cv_scores = cross_val_score(model, X_encoded, y, cv=cv_folds)
        metrics['cv_scores'] = cv_scores.tolist()
        metrics['cv_mean'] = float(cv_scores.mean())
        metrics['cv_std'] = float(cv_scores.std())
        
        # Feature importance
        feature_importance = self._get_feature_importance(model, X_encoded.columns)
        
        # Generate model ID
        model_id = f"model_{dataset_id[:8]}_{model_type}_{uuid.uuid4().hex[:8]}"
        
        # Save model
        model_path = self._save_model(model, model_id, X_encoded.columns.tolist())
        
        # Metadata
        metadata = {
            'model_id': model_id,
            'dataset_id': dataset_id,
            'target_column': target_column,
            'task_type': task_type,
            'model_type': model_type,
            'config': config,
            'metrics': metrics,
            'feature_importance': feature_importance,
            'feature_names': X_encoded.columns.tolist(),
            'training_size': len(X_train),
            'test_size': len(X_test),
            'storage_path': model_path
        }
        
        # Save metadata
        self._save_metadata(model_id, metadata)
        
        return metadata
    
    def _compute_classification_metrics(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        model,
        X_test: pd.DataFrame
    ) -> Dict[str, float]:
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
    ) -> Dict[str, float]:
        """Compute regression metrics"""
        mse = mean_squared_error(y_true, y_pred)
        return {
            'mse': float(mse),
            'rmse': float(np.sqrt(mse)),
            'mae': float(mean_absolute_error(y_true, y_pred)),
            'r2': float(r2_score(y_true, y_pred))
        }
    
    def _get_feature_importance(self, model, feature_names: List[str]) -> Dict[str, float]:
        """Extract feature importance"""
        if hasattr(model, 'feature_importances_'):
            importances = model.feature_importances_
            return {
                name: float(imp)
                for name, imp in sorted(
                    zip(feature_names, importances),
                    key=lambda x: x[1],
                    reverse=True
                )[:20]  # Top 20 features
            }
        elif hasattr(model, 'coef_'):
            coefs = np.abs(model.coef_.flatten())
            return {
                name: float(coef)
                for name, coef in sorted(
                    zip(feature_names, coefs),
                    key=lambda x: x[1],
                    reverse=True
                )[:20]
            }
        else:
            return {}
    
    def _save_model(self, model, model_id: str, feature_names: List[str]) -> str:
        """Save model to S3"""
        import tempfile
        
        # Save model and metadata
        model_data = {
            'model': model,
            'feature_names': feature_names
        }
        
        with tempfile.NamedTemporaryFile(suffix='.pkl', delete=False) as tmp:
            pickle.dump(model_data, tmp)
            tmp.flush()
            
            model_key = f"models/{model_id}/model.pkl"
            self.s3_client.upload_file(tmp.name, self.bucket_name, model_key)
            os.unlink(tmp.name)
        
        return f"s3://{self.bucket_name}/{model_key}"
    
    def _save_metadata(self, model_id: str, metadata: Dict[str, Any]):
        """Save model metadata to S3"""
        import json
        
        metadata_key = f"models/{model_id}/metadata.json"
        metadata_json = json.dumps(metadata, indent=2, default=str)
        
        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=metadata_key,
            Body=metadata_json.encode()
        )
    
    def load_model(self, model_id: str) -> tuple:
        """Load model from S3"""
        import tempfile
        
        model_key = f"models/{model_id}/model.pkl"
        
        with tempfile.NamedTemporaryFile(suffix='.pkl', delete=False) as tmp:
            self.s3_client.download_file(self.bucket_name, model_key, tmp.name)
            
            with open(tmp.name, 'rb') as f:
                model_data = pickle.load(f)
            
            os.unlink(tmp.name)
        
        return model_data['model'], model_data['feature_names']
    
    def predict(self, model_id: str, data: pd.DataFrame) -> np.ndarray:
        """Make predictions"""
        model, feature_names = self.load_model(model_id)
        
        # Encode and align features
        data_encoded = pd.get_dummies(data)
        
        # Ensure same features as training
        for col in feature_names:
            if col not in data_encoded.columns:
                data_encoded[col] = 0
        
        data_encoded = data_encoded[feature_names]
        
        return model.predict(data_encoded)
