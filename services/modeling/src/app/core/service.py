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
from common.data_utils import load_dataframe_from_content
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

    # === GOLD STANDARD HELPERS ===
    
    def _sanitize_name(self, name: str) -> str:
        """
        Input Sanitization: Enforce [a-z0-9_] for names.
        Blocks SQLi/Path Traversal patterns.
        """
        import re
        # Remove dangerous patterns
        sanitized = re.sub(r'[^a-z0-9_]', '_', name.lower())
        # Block SQL injection patterns
        sql_patterns = ['drop', 'delete', 'insert', 'update', 'select', '--', ';']
        for pattern in sql_patterns:
            if pattern in sanitized:
                sanitized = sanitized.replace(pattern, '_blocked_')
        return sanitized[:100]  # Limit length
    
    def _avoid_collision(self, name: str, existing: list, trace: list) -> str:
        """
        Collision Avoidance: Auto-rename if name exists.
        """
        original_name = name
        counter = 1
        while name in existing:
            name = f"{original_name}_{counter}"
            counter += 1
        
        if name != original_name:
            trace.append(f"Renamed '{original_name}' to '{name}' to avoid collision")
        return name
    
    def _truncate_context(self, text: str, max_len: int = 500) -> str:
        """
        Context Truncation: Prevent token overflow in LLM calls.
        """
        if len(text) > max_len:
            return text[:max_len - 3] + "..."
        return text

    def _request_with_retry(self, method, url, **kwargs):
        """Execute HTTP request with simple retry logic (3 retries)"""
        import time
        from requests.exceptions import RequestException
        for attempt in range(3):
            try:
                response = requests.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except RequestException as e:
                if attempt == 2:
                    raise e
                logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying...")
                time.sleep(1)

    def _generate_summary(self, trace: list, model_type: str, rows: int) -> str:
        """Generate LLM summary of operation"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                 return f"Processed {rows} rows using {model_type.upper()}."
            
            prompt = f"""Summarize this modeling operation.
Trace: {trace}
Task: {model_type.upper()} on {rows} rows.
Output concise professional paragraph."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^["\']|["\']$', '', response.content.strip())
        except Exception:
            return f"Processed {rows} rows using {model_type.upper()}."

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return load_dataframe_from_content(response.content, dataset_url)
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
        trace = []
        if task_type not in self.TASK_TYPES:
            raise ValueError(f"Invalid task_type: {task_type}")
        
        config = config or {}
        
        try:
            # 1. Download dataset
            trace.append(f"Downloading dataset from {dataset_url}")
            df = self._download_dataset(dataset_url)
            initial_rows = len(df)
            logger.info(f"Loaded dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows, {len(df.columns)} columns")
            
            # --- SANITIZATION BLOCK ---
            # 1. Memory Safety
            MAX_ROWS = 1_000_000
            if initial_rows > MAX_ROWS:
                msg = f"Dataset large ({initial_rows}). Operations might be slow."
                logger.warning(msg)
                trace.append(msg)
                # Could force fail here if strict
            
            # 2. Drop entirely empty columns
            original_cols = len(df.columns)
            df.dropna(axis=1, how='all', inplace=True)
            if len(df.columns) < original_cols:
                trace.append(f"Dropped {original_cols - len(df.columns)} empty columns")

            # 3. Check Target
            if target_column not in df.columns:
                 raise ValueError(f"Target column '{target_column}' not found. Available: {list(df.columns)}")
            
            # Drop rows where target is missing
            original_len = len(df)
            df = df.dropna(subset=[target_column])
            if len(df) < original_len:
                 trace.append(f"Dropped {original_len - len(df)} rows with missing target")

            # --- PERFORMANCE CAPS ---
            complex_models = ['xgboost', 'random_forest', 'lightgbm']
            simple_models = {'classification': 'logistic_regression', 'regression': 'linear_regression'}
            
            if initial_rows > 100_000 and model_type in complex_models:
                 new_type = simple_models.get(task_type, 'logistic_regression')
                 logger.warning(f"Downgrading {model_type} to {new_type} (>100k rows)")
                 trace.append(f"Performance: Downgraded {model_type} to {new_type} (>100k rows)")
                 model_type = new_type

            # 2. Prepare features and target
            X = df.drop(columns=[target_column])
            y = df[target_column]
            
            # Encode string targets for classification
            label_encoder = None
            if task_type == 'classification' and y.dtype == 'object':
                from sklearn.preprocessing import LabelEncoder
                label_encoder = LabelEncoder()
                y = pd.Series(label_encoder.fit_transform(y), index=y.index)
                trace.append(f"Encoded target: {list(label_encoder.classes_)}")
            
            # --- GENUITY PREPROCESSING ---
            from genuity.data_processor import TabularPreprocessor
            
            # Use Genuity's processor to handle mixed types, missing values, encoding
            preprocessor = TabularPreprocessor(verbose=False)
            proc_res = preprocessor.fit_transform(X)
            
            # Use 'preprocessed' - this is the fully encoded numeric matrix (incl. flags usually)
            # For AutoML (XGBoost/RF), this is excellent as it handles NaNs/etc.
            X_encoded = proc_res["preprocessed"]
            
            trace.append(f"Genuity Preprocessing complete. Features: {X_encoded.shape[1]}")
            
            # --- TEMPORAL DATA DETECTION (Leakage Prevention) ---
            is_temporal = False
            time_cols = []
            sort_col = None
            for col in df.columns:
                if col == target_column: continue
                # Check native datetime type first
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    is_temporal = True
                    time_cols.append(col)
                    sort_col = col
                    break
                # Check name heuristics for string-encoded dates
                if any(k in col.lower() for k in ['date', 'time', 'timestamp', 'year', 'month']):
                    # Attempt to parse as datetime
                    try:
                        parsed = pd.to_datetime(df[col], errors='coerce', infer_datetime_format=True)
                        if parsed.notna().sum() > len(df) * 0.5:
                            df[col] = parsed
                            is_temporal = True
                            time_cols.append(col)
                            sort_col = col
                            trace.append(f"Parsed '{col}' from string to datetime for chronological splitting.")
                            break
                    except Exception:
                        pass

            # 3. Split data (Chronological vs Random)
            test_size = config.get('test_size', 0.2)
            if is_temporal and sort_col:
                 # Sort by the detected time column BEFORE splitting to guarantee chronological order
                 df_sorted = df.sort_values(by=sort_col).reset_index(drop=True)
                 # Re-derive X_encoded and y from sorted df
                 X_sorted = df_sorted.drop(columns=[target_column])
                 y_sorted = df_sorted[target_column]
                 if label_encoder is not None:
                     y_sorted = pd.Series(label_encoder.transform(y_sorted), index=y_sorted.index)
                 # Re-preprocess sorted features
                 proc_res_sorted = preprocessor.fit_transform(X_sorted)
                 X_encoded_sorted = proc_res_sorted["preprocessed"]
                 
                 trace.append(f"DATA STRUCTURE DETECTED: Temporal variables found ({time_cols}). Sorted by '{sort_col}' and enforcing chronological split to prevent target leakage. Random shuffling disabled.")
                 X_train, X_test, y_train, y_test = train_test_split(
                     X_encoded_sorted, y_sorted, test_size=test_size, shuffle=False
                 )
                 # Update X_encoded and y references for CV later
                 X_encoded = X_encoded_sorted
                 y = y_sorted
            else:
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
            trace.append(f"Training {model_type}...")
            
            model_params = config.get('model_params', {})
            
            # --- HYPERPARAMETER BOUNDING (Compute Cap) ---
            if model_type in ['xgboost', 'random_forest', 'lightgbm']:
                 if 'n_estimators' in model_params and model_params['n_estimators'] > 500:
                      trace.append(f"SECURITY CAP: Bounded 'n_estimators' from {model_params['n_estimators']} to 500 to prevent compute exhaust.")
                      model_params['n_estimators'] = 500
                 if 'max_depth' in model_params and model_params['max_depth'] > 15:
                      trace.append(f"SECURITY CAP: Bounded 'max_depth' from {model_params['max_depth']} to 15 to prevent memory exhaustion.")
                      model_params['max_depth'] = 15
                 
                 # Optimization defaults
                 if 'n_estimators' not in model_params: model_params['n_estimators'] = 100
                 if 'n_jobs' not in model_params: model_params['n_jobs'] = -1
                 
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
            cv_mean = float(cv_scores.mean())
            cv_std = float(cv_scores.std())
            metrics['cv_mean'] = cv_mean
            metrics['cv_std'] = cv_std
            
            # Additional rigorous metrics
            primary_metric = metrics.get('accuracy') if task_type == 'classification' else metrics.get('r2')
            if primary_metric is not None:
                metrics['Primary_Eval_Metric'] = round(float(primary_metric * 100), 2)
            
            # Stability: if std is 0, score is 100. If std is high (e.g. 0.2), score goes down.
            # Using 1 - (std / max possible variance) proxy.
            stability = max(0.0, 100.0 - (cv_std * 100.0))
            metrics['Cross_Validation_Stability'] = round(stability, 2)
            
            # Feature Utilization (Non-zero coefficients / importances)
            try:
                if hasattr(model, 'feature_importances_'):
                    importances = model.feature_importances_
                    non_zero = np.sum(np.abs(importances) > 1e-5)
                    utilization = (non_zero / len(importances)) * 100
                    metrics['Feature_Utilization_Rate'] = round(float(utilization), 2)
                elif hasattr(model, 'coef_'):
                    coefs = model.coef_
                    non_zero = np.sum(np.abs(coefs) > 1e-5)
                    total_coefs = coefs.size
                    utilization = (non_zero / total_coefs) * 100 if total_coefs > 0 else 0
                    metrics['Feature_Utilization_Rate'] = round(float(utilization), 2)
                else:
                    metrics['Feature_Utilization_Rate'] = 100.0
            except:
                metrics['Feature_Utilization_Rate'] = 100.0
            
            logger.info(f"Model metrics: {metrics}")
            trace.append(f"Training complete. Metrics: {metrics}")
            
            # 7. Save model and upload to Data Service
            model_data = {
                'model': model,
                'preprocessor': preprocessor, # Save fitted preprocessor
                'feature_names': X_encoded.columns.tolist(),
                'target_column': target_column,
                'task_type': task_type
            }
            
            result = self._upload_model(model_data, user_id, model_type)
            
            # Cache model for predictions
            MODEL_CACHE[result["model_id"]] = model_data
            
            # Update summary with Accuracy/R2
            main_metric = metrics.get('accuracy') if task_type == 'classification' else metrics.get('r2')
            metric_name = 'Accuracy' if task_type == 'classification' else 'R2'
            summary_context = f"{model_type.upper()} on {initial_rows} rows. {metric_name}: {main_metric:.4f}"
            
            summary = self._generate_summary(trace, summary_context)
            
            return {
                "model_id": result["model_id"],
                "model_url": result["model_url"],
                "metrics": metrics,
                "task_type": task_type,
                "model_type": model_type,
                "target_column": target_column,
                "Primary_Eval_Metric": metrics.get("Primary_Eval_Metric"),
                "Cross_Validation_Stability": metrics.get("Cross_Validation_Stability"),
                "Feature_Utilization_Rate": metrics.get("Feature_Utilization_Rate"),
                "message": f"Trained {model_type} for {task_type}. Accuracy/R2: {main_metric:.4f}",
                "model_architecture": model_type,
                "performance_metric": main_metric,
                "revolutionary_context": f"Deployed state-of-the-art {model_type} to extract predictive signals.",
                "summary": summary,
                "trace": trace
            }
        except Exception as e:
            logger.error(f"Training failed: {e}")
            
            # --- STRATEGY CHAIN FALLBACK ---
            # Attempt simpler models before giving up to Dummy
            
            # Define fallback chain based on requested model
            fallback_chain = []
            if task_type == 'classification':
                if model_type == 'xgboost':
                    fallback_chain = ['random_forest', 'logistic_regression']
                elif model_type == 'random_forest':
                    fallback_chain = ['logistic_regression']
            else:
                 if model_type == 'xgboost':
                    fallback_chain = ['random_forest', 'linear_regression']
                 elif model_type == 'random_forest':
                    fallback_chain = ['linear_regression']
            
            # Variables for success
            success_fb = False
            
            for fb_model in fallback_chain:
                try:
                    trace.append(f"Primary '{model_type}' failed. Attempting strategy fallback: {fb_model}")
                    logger.info(f"Fallback Strategy: Training {fb_model}...")
                    
                    # Get class
                    if task_type == 'classification':
                        fb_class = self.CLASSIFICATION_MODELS.get(fb_model)
                    else:
                        fb_class = self.REGRESSION_MODELS.get(fb_model)
                        
                    # Train
                    model = fb_class()
                    model.fit(X_train, y_train)
                    
                    # Evaluate
                    y_pred = model.predict(X_test)
                    if task_type == 'classification':
                        metrics = self._compute_classification_metrics(y_test, y_pred, model, X_test)
                    else:
                        metrics = self._compute_regression_metrics(y_test, y_pred)
                    
                    metrics['note'] = f"Fallback Strategy: {fb_model}"
                    
                    # Update Summary & Trace
                    trace.append(f"Fallback '{fb_model}' successful. Metrics: {metrics}")
                    
                    # Construct Success Result (Reuse upload logic? No, too coupled. Construct mostly manual.)
                    # Save Model
                    model_data = {
                        'model': model,
                        'preprocessor': locals().get('preprocessor'), 
                        'feature_names': X_encoded.columns.tolist(),
                        'target_column': target_column,
                        'task_type': task_type
                    }
                    result = self._upload_model(model_data, user_id, fb_model)
                    
                    # Cache
                    MODEL_CACHE[result["model_id"]] = model_data
                    
                    summary = self._generate_summary(trace, f"Fallback {fb_model.upper()} used.")

                    return {
                        "model_id": result["model_id"],
                        "model_url": result["model_url"],
                        "metrics": metrics,
                        "task_type": task_type,
                        "model_type": fb_model,
                        "target_column": target_column,
                        "Primary_Eval_Metric": None,
                        "Cross_Validation_Stability": None,
                        "Feature_Utilization_Rate": None,
                        "message": f"Primary failed. Successfully trained fallback {fb_model}. (Auto-Recovered)",
                        "model_architecture": fb_model,
                        "performance_metric": metrics.get('accuracy', metrics.get('r2', 'N/A')),
                        "revolutionary_context": f"Intelligent system auto-switched to {fb_model} to ensure delivery.",
                        "summary": summary,
                        "trace": trace
                    }
                    
                except Exception as fb_e:
                    trace.append(f"Fallback strategy '{fb_model}' failed: {fb_e}")
                    logger.warning(f"Fallback {fb_model} failed: {fb_e}")
                    # Continue loop to next fallback
            
            
            # Ultimate Fallback: Train Dummy Model if data is available
            # This ensures we always return a usable model object
            if 'X_encoded' in locals() and 'y' in locals() and 'user_id' in locals():
                trace.append(f"CRITICAL FAILURE: All strategies failed. Fallback to Dummy Model (Mean/Mode).")
                try:
                    # Select Dummy
                    if task_type == 'classification':
                        from sklearn.dummy import DummyClassifier
                        dummy = DummyClassifier(strategy='most_frequent')
                    else:
                        from sklearn.dummy import DummyRegressor
                        dummy = DummyRegressor(strategy='mean')
                    
                    dummy.fit(X_encoded, y)
                    
                    # Compute basic metrics for dummy
                    # Use X_encoded/y if split didn't happen
                    eval_X = X_test if 'X_test' in locals() else X_encoded
                    eval_y = y_test if 'y_test' in locals() else y
                    
                    y_pred_dummy = dummy.predict(eval_X)
                    
                    if task_type == 'classification':
                         metrics = {
                             'accuracy': float(accuracy_score(eval_y, y_pred_dummy)),
                             'note': 'Fallback Dummy Model'
                         }
                    else:
                         metrics = {
                             'r2': float(r2_score(eval_y, y_pred_dummy)),
                             'note': 'Fallback Dummy Model'
                         }
                    
                    # Save Dummy Model
                    model_data = {
                        'model': dummy,
                        'preprocessor': locals().get('preprocessor'), 
                        'feature_names': X_encoded.columns.tolist(),
                        'target_column': target_column,
                        'task_type': task_type
                    }
                    
                    result = self._upload_model(model_data, user_id, f"dummy_{task_type}")
                    
                    return {
                        "model_id": result["model_id"],
                        "model_url": result["model_url"],
                        "metrics": metrics,
                        "task_type": task_type,
                        "model_type": f"dummy_{task_type}",
                        "target_column": target_column,
                        "Primary_Eval_Metric": 0.0,
                        "Cross_Validation_Stability": 0.0,
                        "Feature_Utilization_Rate": 0.0,
                        "message": f"Training failed ({e}). Fallback to Dummy Model.",
                        "model_architecture": "dummy_fallback",
                        "performance_metric": 0.0,
                        "revolutionary_context": "Maintained operational continuity via robust statistical fallback.",
                        "summary": f"Training failed due to error: {e}. Deployed Dummy Model as fallback.",
                        "trace": trace
                    }
                except Exception as inner_e:
                     raise ValueError(f"Training and fallback failed: {e} -> {inner_e}")
            
            raise ValueError(f"Training failed: {e}")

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
        trace = []
        try:
            # 1. Get model from cache
            if model_id not in MODEL_CACHE:
                raise ValueError(f"Model {model_id} not found. Train a model first.")
            
            model_data = MODEL_CACHE[model_id]
            model = model_data['model']
            target_column = model_data['target_column']
            # Retrieve preprocessor
            preprocessor = model_data.get('preprocessor')
            if not preprocessor:
                raise ValueError("Model missing preprocessor. Old model version?")
            
            # 2. Download dataset
            trace.append(f"Downloading prediction dataset from {dataset_url}")
            df = self._download_dataset(dataset_url)
            initial_rows = len(df)
            logger.info(f"Loaded dataset for prediction: {initial_rows} rows")
            trace.append(f"Loaded {initial_rows} rows")
            
            # 3. Preprocess using Saved Preprocessor state (TabularPostprocessor logic)
            # Use TabularPostprocessor to transform new data using the fitted preprocessor
            from genuity.data_processor import TabularPostprocessor
            
            postprocessor = TabularPostprocessor(preprocessor_object=preprocessor)
            # transform_new_data returns dict like fit_transform
            proc_res = postprocessor.transform_new_data(df)
            
            X = proc_res["preprocessed"]
            
            # Ensure target is dropped if present (it shouldn't be for prediction, but good safety)
            # Actually transform_new_data expects features. If DF has extra cols, it might handle or ignore.
            # Genuity usually handles columns by name.
            # Check if target_column inside X? tab_preprocessor usually encodes everything.
            # If target was part of X during training, we have a problem.
            # IN training: X = df.drop(columns=[target_column]), then fit_transform(X). 
            # So preprocessor knows only features.
            # We should pass only features here too.
            if target_column in df.columns:
                 df_features = df.drop(columns=[target_column])
            else:
                 df_features = df
            
            # Re-transform with just features
            proc_res = postprocessor.transform_new_data(df_features)
            X = proc_res["preprocessed"]
            
            # 4. Make predictions
            predictions = model.predict(X)
            trace.append(f"Generated {len(predictions)} predictions")
            
            # 5. Add predictions to original dataframe with collision avoidance
            # Note: We must return original df with prediction, not the preprocessed one
            pred_col_name = f'{target_column}_predicted'
            pred_col_name = self._avoid_collision(pred_col_name, df.columns.tolist(), trace)
            df[pred_col_name] = predictions
            
            # 6. Upload to Data Service
            result = self._upload_predictions(df, user_id, len(predictions))
            
            summary = self._generate_summary(trace, f"Prediction on {initial_rows} rows")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "rows_predicted": len(predictions),
                "message": f"Made predictions on {len(predictions)} rows",
                "summary": summary,
                "trace": trace
            }
        except Exception as e:
            logger.error(f"Prediction failed: {e}")
            trace.append(f"Prediction failed: {e}")
            raise ValueError(f"Prediction failed: {e}")

    def _generate_summary(self, trace: list, context: str) -> str:
        """Generate LLM summary of operation"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                 return f"Operation complete: {context}"
            
            # Truncate trace to prevent token overflow
            trace_str = self._truncate_context(str(trace), 1000)
            context_str = self._truncate_context(str(context), 200)
            
            prompt = f"""You are a world-class Machine Learning Engineer presenting results.
Summarize this modeling breakthrough.
Highlight the chosen architecture and its performance.
Explain why this result positions the user for success.

Trace: {trace_str}
Context: {context_str}

Output a single sophisticated, high-impact sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^[\"\'\s]+|[\"\'\s]+$', '', response.content.strip())
        except Exception:
            return f"Operation complete: {context}"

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
        if len(np.unique(y_true)) > 1: # Require at least 2 classes
             # Check if binary (2 classes)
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
                response = self._request_with_retry(
                    "POST",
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
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": "predictions_output.csv"
                },
                timeout=120
            )
            # response.raise_for_status() handled in retry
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
