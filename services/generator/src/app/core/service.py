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
from common.data_utils import load_dataframe_from_content
from scipy import stats
import numpy as np

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# Local storage for generator metadata and models (in-memory for now, can be Redis/DB)
_generators: Dict[str, Dict[str, Any]] = {}
_models: Dict[str, Any] = {}


class BootstrapModel:
    """Simple bootstrap resampling model for fallback"""
    def __init__(self, df):
        self.df = df
    def sample(self, num_rows):
        return self.df.sample(n=num_rows, replace=True)


class GeneratorService:
    """Service for training and sampling generative models - uses GCS URLs"""
    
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
                    logger.error(f"Request failed after 3 attempts: {e}")
                    raise e
                logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying in 1s...")
                time.sleep(1)
    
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
        epochs: int = 500,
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
            "error": None,
            "summary": None,
            "trace": []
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
            trace = ["Starting training job"]
            logger.info(f"Downloading dataset for generator {generator_id}")
            trace.append(f"Downloading dataset from {meta['dataset_url']}")
            
            response = self._request_with_retry("GET", meta["dataset_url"], timeout=120)
            df = load_dataframe_from_content(response.content, meta["dataset_url"])
            
            initial_rows = len(df)
            logger.info(f"Loaded dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows")
            
            # --- SANITIZATION BLOCK ---
            # 1. Memory Safety
            MAX_ROWS = 1_000_000
            if initial_rows > MAX_ROWS:
                msg = f"Dataset large ({initial_rows}). Training might be slow or fail."
                logger.warning(msg)
                trace.append(msg)
                # Maybe force lightweight model?
            
            # 2. Drop empty columns
            df.dropna(axis=1, how='all', inplace=True)
            
            # --- PERFORMANCE CAPS ---
            original_type = meta["model_type"].lower()
            model_type = original_type
            
            # Downgrade CTGAN logic
            if model_type == "ctgan" and initial_rows > 20_000:
                logger.warning(f"Dataset size ({initial_rows}) too large for CTGAN. Downgrading to TVAE.")
                model_type = "tvae"
                trace.append("Performance: Downgraded CTGAN to TVAE (>20k rows)")
                meta["model_type"] = "tvae" # persist change
            
            # Downgrade TVAE logic
            if model_type == "tvae" and initial_rows > 50_000:
                 # Copula is faster
                 logger.warning(f"Dataset size ({initial_rows}) large. Downgrading to Copula.")
                 model_type = "copula"
                 trace.append("Performance: Downgraded TVAE to Copula (>50k rows)")
                 meta["model_type"] = "copula"

            meta["trace"] = trace

            
            # 3. Fit model (Primary Attempt)
            try:
                self._train_implementation(model_type, df, meta, generator_id)
                
                # Success
                meta["status"] = "ready"
                meta["trace"].append(f"Training completed successfully using {model_type}")
                meta["summary"] = self._generate_summary(trace, model_type, initial_rows)
                logger.info(f"Training completed for generator {generator_id}")

            except Exception as e:
                # Fallback handled in main try block's except Exception below is messy.
                # Let's RAISE here to trigger the fallback logic in the outer block?
                # No, better to handle the whole "Try Primary -> Try Fallbacks" block here clearly.
                raise e 
            
        except Exception as e:
            # OUTER ERROR HANDLER - Implements Fallback
            # This block catches errors from step 1 (download) or step 3 (training)
            
            # If download failed, e is from step 1, we can't do much.
            if "Downloading" in str(e) or "Loaded" not in str(meta.get("trace", [])):
                 meta["status"] = "failed"
                 meta["error"] = str(e)
                 if "trace" in meta: meta["trace"].append(f"Fatal error (Download/Init): {e}")
                 return

            # If we are here, download likely worked, training failed.
            # Implement Fallback Chain
            trace = meta["trace"] 
            model_type = meta["model_type"] # The one that failed
            
            trace.append(f"Primary model '{model_type}' failed: {e}")
            logger.warning(f"Primary model '{model_type}' failed. Attempting fallback.")
            
            fallback_models = []
            if model_type == "ctgan":
                fallback_models = ["tvae", "copula", "masked_predictor", "bootstrap"]
            elif model_type == "tvae":
                fallback_models = ["copula", "masked_predictor", "bootstrap"]
            elif model_type == "tabudiff":
                fallback_models = ["tvae", "copula", "masked_predictor", "bootstrap"]
            elif model_type == "masked_predictor":
                fallback_models = ["copula", "tvae", "bootstrap"]
            else:
                 fallback_models = ["bootstrap"]
            
            success_fallback = False
            for fb_type in fallback_models:
                try:
                    trace.append(f"Attempting fallback: {fb_type}")
                    logger.info(f"Fallback: Training {fb_type}...")
                    
                    self._train_implementation(fb_type, df, meta, generator_id)
                    
                    meta["model_type"] = fb_type
                    trace.append(f"Fallback '{fb_type}' successful")
                    success_fallback = True
                    break 
                except Exception as fb_e:
                    trace.append(f"Fallback '{fb_type}' failed: {fb_e}")
                    logger.error(f"Fallback {fb_type} failed: {fb_e}")
            
            if success_fallback:
                meta["status"] = "ready"
                meta["trace"].append("Training completed via fallback.")
                meta["summary"] = self._generate_summary(trace, meta.get("model_type"), initial_rows)
            else:
                 meta["status"] = "failed"
                 meta["error"] = f"All models failed including bootstrap. Primary: {e}"
                 meta["trace"].append("All fallbacks failed. Training aborted.")
            


    def _train_implementation(self, model_type, df, meta, generator_id):
        """Helper to train specific model type"""
        if model_type == "bootstrap":
            trace = meta.get("trace", [])
            trace.append("Initializing Bootstrap Fallback Model")
            model = BootstrapModel(df)
            _models[generator_id] = model
            return
            
        elif model_type == "masked_predictor":
            from genuity.core_generator.masked_predictor.utils.api import MaskedPredictorAPI
            model = MaskedPredictorAPI()
            model.fit(df)
            _models[generator_id] = model
            return

        elif model_type == "ctgan":
            from genuity.core_generator.ctgan import CTGANAPI
            from genuity.data_processor import TabularPreprocessor
            
            # Standard Genuity Preprocessor (Defaults)
            preprocessor = TabularPreprocessor(verbose=False)
            proc_res = preprocessor.fit_transform(df)
            cont_df = proc_res.get("continuous")
            cat_df = proc_res.get("categorical")
            
            # --- CTGAN Data Alignment Fix ---
            if cont_df is None or cat_df is None:
                 # Fallback: Use full preprocessed (may contain flags)
                 train_data = proc_res["preprocessed"].values
                 output_info = preprocessor.get_output_info()
                 # Assuming indices cover everything if we use full dataset
                 n_cols = train_data.shape[1]
                 cont_indices = [] # hard to guess
                 cat_indices = [] # hard to guess
                 # Actually, if we use full preprocessed, we should trust output_info?
                 # But documentation warns against passing metadata. 
                 # Let's rely on the split path which Genuity defaults usually provide.
            else:
                 # Standard Flow: Concat [Continuous, Categorical]
                 # This EXCLUDES outlier flags and other metadata columns
                 train_df = pd.concat([cont_df, cat_df], axis=1)
                 train_data = train_df.values
                 
                 # SAVE the exact column names we used for reconstruction!
                 meta["model_features"] = list(train_df.columns)
                 
                 n_cont = len(cont_df.columns)
                 n_cat = len(cat_df.columns)
                 
                 # Indices in our new training matrix
                 continuous_cols = list(range(n_cont))
                 categorical_cols = list(range(n_cont, n_cont + n_cat))
                 
                 # RE-INDEX output_info to match [Continuous, Categorical] structure
                 # CRITICAL: Genuity output_info includes Flags/Metadata. We MUST filter by valid Categorical names.
                 
                 col_info = preprocessor.get_column_info()
                 valid_cat_names = set(col_info.get('categorical_columns', []))
                 
                 # Get flag names to explicitly exclude
                 flag_df = proc_res.get("outlier_flags")
                 flag_names = set(flag_df.columns) if flag_df is not None else set()
                 
                 reindexed_output_info = []
                 current_idx = n_cont
                 
                 for info in preprocessor.get_output_info():
                     name = info.get('name')
                     # Only process legitimate categorical columns that are NOT flags
                     if name not in valid_cat_names or name in flag_names:
                         continue

                     width = info['end_idx'] - info['start_idx']
                     
                     new_info = info.copy()
                     new_info['start_idx'] = current_idx
                     new_info['end_idx'] = current_idx + width
                     reindexed_output_info.append(new_info)
                     
                     current_idx += width
                 
                 # Recalculate dimensions based on what we actually have
                 final_cat_width = current_idx - n_cont
                 
                 # Correction: If n_cat from dataframe != final_cat_width from output_info
                 # It means cat_df contains columns NOT in output_info? (Unlikely for OneHot)
                 # OR cat_df has fewer columns (e.g. dropped constant)?
                 # We TRUST the reindexed_output_info for the categorical block definition.
                 # And we must ensure categorical_cols indices match.
                 
                 n_total = current_idx
                 
                 # Indices UPDATE
                 continuous_cols = list(range(n_cont))
                 categorical_cols = list(range(n_cont, n_total))
                 
                 # Verify Data Shape Match
                 if train_data.shape[1] != n_total:
                     logger.warning(f"Data shape {train_data.shape[1]} vs Info width {n_total}. Adjusting data slice.")
                     # If we have extra cols in train_data (e.g. cat_df has more cols than info?), slice it.
                     # If we have fewer, we are in trouble.
                     if train_data.shape[1] > n_total:
                         train_data = train_data[:, :n_total]
                     else:
                         # This should not happen if valid_cat_names matches cat_df
                         pass
                 
                 logger.info(f"DEBUG CTGAN: Final Re-indexed Width: {n_total} (Cont: {n_cont}, Cat: {final_cat_width})")
                 
                 model = CTGANAPI()
                 model.fit(
                     data=train_data,
                     continuous_cols=continuous_cols,
                     categorical_cols=categorical_cols,
                     epochs=meta["epochs"],
                     batch_size=meta["batch_size"],
                     output_info=reindexed_output_info
                 )
            _models[f"{generator_id}_preprocessor"] = preprocessor

        elif model_type == "tvae":
            from genuity.core_generator.tvae import TVAEAPI
            model = TVAEAPI()
            model.fit(df, epochs=meta["epochs"])
            
        elif model_type == "copula":
            from genuity.core_generator.copula import CopulaAPI
            from genuity.data_processor import TabularPreprocessor
            
            
            preprocessor = TabularPreprocessor(verbose=False)
            proc_res = preprocessor.fit_transform(df)
            train_df = proc_res["preprocessed"] 
            output_info = preprocessor.get_output_info()
            cat_indices = []
            for info in output_info:
                cat_indices.extend(range(info['start_idx'], info['end_idx']))
            n_features = train_df.shape[1]
            cont_indices = [i for i in range(n_features) if i not in cat_indices]
            
            meta["model_features"] = list(train_df.columns)
            
            model = CopulaAPI()
            model.fit(
                data=train_df.values,
                continuous_cols=cont_indices,
                categorical_cols=cat_indices,
                pretransformed=True,
                output_info=output_info
            )
            _models[f"{generator_id}_preprocessor"] = preprocessor

        elif model_type == "tabudiff":
            from genuity.core_generator.tabudiff import TabuDiffBasicAPI
            from genuity.data_processor import TabularPreprocessor
            
            preprocessor = TabularPreprocessor(verbose=False)
            proc_res = preprocessor.fit_transform(df)
            train_df = proc_res["preprocessed"]
            model = TabuDiffBasicAPI()
            model.fit_dataframe(train_df, verbose=False)
            _models[f"{generator_id}_preprocessor"] = preprocessor
            
        else:
            raise ValueError(f"Unknown model type: {model_type}")
        
        _models[generator_id] = model

    def _generate_summary(self, trace: list, model_type: str, rows: int) -> str:
        """Generate LLM summary of training"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                 return f"Trained {model_type.upper()} model on {rows} rows."
            
            prompt = f"""Summarize this generator training job.
Trace: {trace}
Task: Train {model_type} on {rows} rows.
Output concise professional paragraph."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^["\']|["\']$', '', response.content.strip())
        except Exception:
            return f"Trained {model_type.upper()} model on {rows} rows."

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
            "created_at": meta.get("created_at"),
            "summary": meta.get("summary"),
            "trace": meta.get("trace")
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
        
        # Check for preprocessor
        preprocessor = _models.get(f"{generator_id}_preprocessor")
        
        # 1. Generate synthetic data
        logger.info(f"Generating {num_rows} synthetic rows from generator {generator_id}")
        
        if meta["model_type"] == "tabudiff":
            # TabuDiff logic
            raw_syn = model.generate_dataframe(num_samples=num_rows)
            # Postprocess
            if preprocessor:
                 if hasattr(preprocessor, 'feature_names_'):
                     raw_syn.columns = preprocessor.feature_names_
                 from genuity.data_processor import TabularPostprocessor
                 post = TabularPostprocessor(preprocessor_object=preprocessor)
                 synthetic_df = post.inverse_transform_modified_data(raw_syn)
            else:
                 synthetic_df = raw_syn

        elif meta["model_type"] in ["ctgan", "copula"]:
            # CTGAN/Copula Logic (Numpy output -> Postprocess)
            raw_syn_numpy = model.generate(n_samples=num_rows)
            
            if "model_features" in meta:
                # Use the exact features we saved during training to prevent shape mismatches
                raw_syn_df = pd.DataFrame(raw_syn_numpy, columns=meta["model_features"])
                from genuity.data_processor import TabularPostprocessor
                post = TabularPostprocessor(preprocessor_object=preprocessor)
                synthetic_df = post.inverse_transform_modified_data(raw_syn_df)
            elif preprocessor and hasattr(preprocessor, 'feature_names_'):
                # Fallback to preprocessor max-features, which might fail if slices occurred
                raw_syn_df = pd.DataFrame(raw_syn_numpy, columns=preprocessor.feature_names_)
                from genuity.data_processor import TabularPostprocessor
                post = TabularPostprocessor(preprocessor_object=preprocessor)
                synthetic_df = post.inverse_transform_modified_data(raw_syn_df)
            else:
                # Ultimate fallback if no preprocessor (shouldn't happen for these)
                synthetic_df = pd.DataFrame(raw_syn_numpy)
                
        elif meta["model_type"] == "tvae":
             # TVAE handles it internally
             synthetic_df = model.generate(num_rows)
             
        elif meta["model_type"] == "masked_predictor":
             synthetic_df = model.generate()
             if num_rows and len(synthetic_df) != num_rows:
                 synthetic_df = synthetic_df.sample(n=num_rows, replace=True)
        
        else:
             synthetic_df = model.sample(num_rows)
        
        # 2. Upload to Data Service
        csv_data = synthetic_df.to_csv(index=False)
        
        try:
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"synthetic_{meta['model_type']}_{num_rows}rows.csv"
                },
                timeout=120
            )
            result = response.json()
            
            logger.info(f"Uploaded synthetic dataset: {result['dataset_id']}")
            
            
            # Download original df for metrics
            try:
                orig_response = self._request_with_retry("GET", meta["dataset_url"], timeout=120)
                orig_df = load_dataframe_from_content(orig_response.content, meta["dataset_url"])
                metrics = self._compute_metrics(orig_df, synthetic_df)
            except Exception as e:
                logger.warning(f"Failed to compute generator metrics: {e}")
                metrics = {}
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "rows_generated": num_rows,
                "Marginal_KS_Score": metrics.get("Marginal_KS_Score"),
                "Volume_Expansion_Ratio": metrics.get("Volume_Expansion_Ratio"),
                "Correlation_Matrix_Distance": metrics.get("Correlation_Matrix_Distance"),
                "message": f"Generated {num_rows} synthetic rows using {meta['model_type']}",
                "summary": meta.get("summary"),
                "trace": meta.get("trace")
            }
            
        except Exception as e:
            logger.error(f"Failed to upload synthetic data: {e}")
            raise ValueError(f"Failed to upload synthetic data: {e}")

    def generate(
        self,
        dataset_url: str,
        user_id: str,
        model_type: str = "ctgan",
        epochs: int = 500,
        batch_size: int = 500,
        num_rows: int = 1000
    ) -> Dict[str, Any]:
        """
        Unified generate: Train model and sample synthetic data in one call.
        This is the preferred endpoint - combines train + sample synchronously.
        """
        trace = []
        
        # 1. Start training metadata
        generator_id = str(uuid.uuid4())
        _generators[generator_id] = {
            "generator_id": generator_id,
            "dataset_url": dataset_url,
            "user_id": user_id,
            "model_type": model_type,
            "epochs": epochs,
            "batch_size": batch_size,
            "status": "running",
            "created_at": datetime.utcnow().isoformat(),
            "error": None,
            "summary": None,
            "trace": trace
        }
        meta = _generators[generator_id]
        
        try:
            # 2. Download dataset
            trace.append("Downloading dataset...")
            logger.info(f"[Generate] Downloading dataset for {generator_id}")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            df = load_dataframe_from_content(response.content, dataset_url)
            
            initial_rows = len(df)
            trace.append(f"Loaded {initial_rows} rows, {len(df.columns)} columns")
            logger.info(f"[Generate] Loaded dataset: {initial_rows} rows")
            
            # 3. Sanitize
            df.dropna(axis=1, how='all', inplace=True)
            
            # 4. Performance caps (auto-downgrade for large datasets)
            if model_type == "ctgan" and initial_rows > 20_000:
                trace.append("Auto-downgrade: CTGAN → TVAE (>20k rows)")
                model_type = "tvae"
                meta["model_type"] = "tvae"
            if model_type == "tvae" and initial_rows > 50_000:
                trace.append("Auto-downgrade: TVAE → Copula (>50k rows)")
                model_type = "copula"
                meta["model_type"] = "copula"
            
            # 5. Train model
            trace.append(f"Training {model_type.upper()} model...")
            self._train_implementation(model_type, df, meta, generator_id)
            trace.append(f"Training complete ({model_type})")
            meta["status"] = "ready"
            
        except Exception as e:
            # Fallback chain
            trace.append(f"Primary model failed: {e}")
            logger.warning(f"[Generate] Primary {model_type} failed, attempting fallback")
            
            fallback_chain = {
                "ctgan": ["tvae", "copula", "masked_predictor", "bootstrap"],
                "tvae": ["copula", "masked_predictor", "bootstrap"],
                "tabudiff": ["tvae", "copula", "masked_predictor", "bootstrap"],
                "masked_predictor": ["copula", "tvae", "bootstrap"],
            }.get(model_type, ["bootstrap"])
            
            success = False
            for fb_type in fallback_chain:
                try:
                    trace.append(f"Fallback: {fb_type}...")
                    self._train_implementation(fb_type, df, meta, generator_id)
                    model_type = fb_type
                    meta["model_type"] = fb_type
                    trace.append(f"Fallback {fb_type} successful")
                    meta["status"] = "ready"
                    success = True
                    break
                except Exception as fb_e:
                    trace.append(f"Fallback {fb_type} failed: {fb_e}")
            
            if not success:
                meta["status"] = "failed"
                raise ValueError(f"All models failed: {e}")
        
        # 6. Sample synthetic data
        trace.append(f"Generating {num_rows} synthetic rows...")
        model = _models.get(generator_id)
        preprocessor = _models.get(f"{generator_id}_preprocessor")
        
        if model_type == "tabudiff":
            raw_syn = model.generate_dataframe(num_samples=num_rows)
            if preprocessor:
                if hasattr(preprocessor, 'feature_names_'):
                    raw_syn.columns = preprocessor.feature_names_
                from genuity.data_processor import TabularPostprocessor
                post = TabularPostprocessor(preprocessor_object=preprocessor)
                synthetic_df = post.inverse_transform_modified_data(raw_syn)
            else:
                synthetic_df = raw_syn
                
        elif model_type in ["ctgan", "copula"]:
            raw_syn_numpy = model.generate(n_samples=num_rows)
            
            if "model_features" in meta:
                raw_syn_df = pd.DataFrame(raw_syn_numpy, columns=meta["model_features"])
                from genuity.data_processor import TabularPostprocessor
                post = TabularPostprocessor(preprocessor_object=preprocessor)
                synthetic_df = post.inverse_transform_modified_data(raw_syn_df)
            elif preprocessor and hasattr(preprocessor, 'feature_names_'):
                raw_syn_df = pd.DataFrame(raw_syn_numpy, columns=preprocessor.feature_names_)
                from genuity.data_processor import TabularPostprocessor
                post = TabularPostprocessor(preprocessor_object=preprocessor)
                synthetic_df = post.inverse_transform_modified_data(raw_syn_df)
            else:
                synthetic_df = pd.DataFrame(raw_syn_numpy)
                
        elif model_type == "tvae":
            synthetic_df = model.generate(num_rows)
            
        elif model_type == "masked_predictor":
            synthetic_df = model.generate()
            if num_rows and len(synthetic_df) != num_rows:
                synthetic_df = synthetic_df.sample(n=num_rows, replace=True)
                
        else:
            synthetic_df = model.sample(num_rows)
        
        trace.append(f"Generated {len(synthetic_df)} rows")
        
        # 7. Upload to Data Service
        csv_data = synthetic_df.to_csv(index=False)
        response = self._request_with_retry(
            "POST",
            f"{DATA_SERVICE_URL}/upload",
            data={
                "user_id": user_id,
                "data": csv_data,
                "filename": f"synthetic_{model_type}_{num_rows}rows.csv"
            },
            timeout=120
        )
        result = response.json()
        trace.append(f"Uploaded to Data Service: {result['dataset_id']}")
        
        # 8. Compute metrics
        metrics = self._compute_metrics(df, synthetic_df)
        
        # 9. Generate summary
        summary = self._generate_summary(trace, model_type, initial_rows)
        
        # Cleanup
        _models.pop(generator_id, None)
        _models.pop(f"{generator_id}_preprocessor", None)
        _generators.pop(generator_id, None)
        
        return {
            "dataset_id": result["dataset_id"],
            "dataset_url": result["dataset_url"],
            "rows_generated": num_rows,
            "model_type": model_type,
            "Marginal_KS_Score": metrics.get("Marginal_KS_Score"),
            "Volume_Expansion_Ratio": metrics.get("Volume_Expansion_Ratio"),
            "Correlation_Matrix_Distance": metrics.get("Correlation_Matrix_Distance"),
            "message": f"Generated {num_rows} synthetic rows using {model_type.upper()}",
            "summary": summary,
            "trace": trace
        }

    def _compute_metrics(self, orig_df: pd.DataFrame, synth_df: pd.DataFrame) -> Dict[str, float]:
        """Compute rigorous statistical metrics for synthetic data generation."""
        metrics = {}
        try:
            # 1. Volume Expansion Ratio (Coverage)
            if len(orig_df) > 0:
                metrics["Volume_Expansion_Ratio"] = round(float(len(synth_df) / len(orig_df)), 2)
            else:
                metrics["Volume_Expansion_Ratio"] = 0.0
                
            # 2. Marginal KS Score (Quality)
            num_cols = [c for c in orig_df.columns if pd.api.types.is_numeric_dtype(orig_df[c])]
            overlaps = []
            
            for col in num_cols:
                if col in synth_df.columns:
                    real_vals = orig_df[col].dropna()
                    synth_vals = synth_df[col].dropna()
                    
                    if len(real_vals) > 5 and len(synth_vals) > 5:
                        ks_stat, _ = stats.ks_2samp(real_vals, synth_vals)
                        overlap = max(0.0, 1.0 - ks_stat)
                        overlaps.append(overlap)
            
            metrics["Marginal_KS_Score"] = round(float(np.mean(overlaps) * 100) if overlaps else 100.0, 2)
            
            # 3. Correlation Matrix Distance (Confidence)
            if len(num_cols) > 1:
                # Align columns
                common_cols = [c for c in num_cols if c in synth_df.columns]
                
                real_corr = orig_df[common_cols].corr().fillna(0).values
                synth_corr = synth_df[common_cols].corr().fillna(0).values
                
                # Mean Absolute Difference of correlation matrices
                mad_corr = np.mean(np.abs(real_corr - synth_corr))
                
                # Max possible difference is 2 (e.g., 1 vs -1). Translate to a 0-100 score where 100 is identical.
                corr_score = max(0.0, (1.0 - (mad_corr / 2.0)) * 100)
                metrics["Correlation_Matrix_Distance"] = round(float(corr_score), 2)
            else:
                metrics["Correlation_Matrix_Distance"] = 100.0
                
        except Exception as e:
            logger.warning(f"Failed to compute generator metrics: {e}")
            
        return metrics
