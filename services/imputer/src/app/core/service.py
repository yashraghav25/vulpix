"""Imputation service using Genuity - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
from typing import Dict, Any

import genuity

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class ImputerService:
    """Missing value imputation using Genuity - uses GCS URLs"""
    
    def __init__(self):
        """Initialize service"""
        self._activate_license()
        
    def _activate_license(self):
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if license_key:
            try:
                genuity.activate_license(license_key)
            except Exception as e:
                logger.warning(f"Genuity license activation failed: {e}")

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

    def _generate_summary(self, trace: list, strategy: str, missing_count: int) -> str:
        """Generate LLM summary of imputation"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                 return f"Imputed {missing_count} cells using {strategy} strategy."
            
            prompt = f"""You are a visionary AI Data Architect. 
Summarize this imputation achievement. Verify the robustness of the {strategy} strategy chosen.
Explain how recovering {missing_count} missing cells unlocks hidden value in the data.

Trace: {trace}
Task: {strategy} imputation on {missing_count} missing cells.

Output a single professional sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^["\']|["\']$', '', response.content.strip())
        except Exception:
             return f"Imputed {missing_count} cells using {strategy} strategy."

    def impute_missing_values(
        self,
        dataset_url: str,
        user_id: str,
        strategy: str = "auto"
    ) -> Dict[str, Any]:
        """
        Impute missing values using Genuity TabularPreprocessor.
        Downloads from GCS URL, uploads result to Data Service.
        """
        trace = []
        try:
            # 1. Download dataset from GCS URL
            trace.append(f"Downloading dataset from {dataset_url}")
            logger.info("Downloading dataset for imputation")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            df = pd.read_csv(io.BytesIO(response.content))
            
            initial_rows = len(df)
            logger.info(f"Loaded dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows")
            
            # --- SANITIZATION & SAFETY ---
            # 1. Memory Safety Check
            MAX_ROWS = 1_000_000
            if initial_rows > MAX_ROWS:
                if strategy == "auto" or strategy == "ml":
                    msg = f"Dataset large ({initial_rows}). Forcing 'mean' strategy for safety."
                    logger.warning(msg)
                    strategy = "mean"
                    trace.append(f"Performance: {msg}")
            
            # 2. Drop entirely empty columns
            original_cols = len(df.columns)
            df.dropna(axis=1, how='all', inplace=True)
            if len(df.columns) < original_cols:
                trace.append(f"Dropped {original_cols - len(df.columns)} empty columns")
            
            # 3. Drop columns with too many missing values (>90%)
            limit = len(df) * 0.9
            df.dropna(axis=1, thresh=len(df)-limit, inplace=True)

            # 4. Record missing values before imputation
            missing_before = df.isna().sum().to_dict()
            missing_mask = df.isna()
            total_missing = int(missing_mask.sum().sum())
            
            if total_missing == 0:
                summary = "No missing values found in dataset."
                trace.append("No imputation needed.")
                return self._upload_and_return(
                    df=df,
                    user_id=user_id,
                    cells_imputed=0,
                    missing_before={},
                    message=summary,
                    summary=summary,
                    trace=trace
                )
            
            trace.append(f"Found {total_missing} missing cells")
            logger.info(f"Found {total_missing} missing cells")
            
            # 3. Use Genuity preprocessor with imputation
            final_strategy = strategy
            try:
                trace.append(f"Attempting imputation with strategy: {strategy}")
                preprocessor = genuity.TabularPreprocessor(
                    imputation_strategy=strategy,
                    verbose=False
                )
                
                result = preprocessor.fit_transform(df)
                preprocessed_df = result['preprocessed']
                
                # Use postprocessor to get back to original space
                postprocessor = genuity.TabularPostprocessor(
                    preprocessor_object=preprocessor,
                    verbose=False
                )
                
                try:
                    imputed_df = postprocessor.inverse_transform_modified_data(preprocessed_df)
                except AttributeError:
                    imputed_df = postprocessor.inverse_transform(preprocessed_df)
                
                trace.append(f"Genuity imputation successful using {strategy}")
                    
            except Exception as e:
                # Fallback
                logger.warning(f"Genuity imputation failed: {e}, using simple imputation fallback")
                trace.append(f"Primary imputation failed: {e}. Falling back to simple imputation.")
                imputed_df = self._simple_impute(df)
                final_strategy = "simple_fallback"
                trace.append("Fallback to Simple Imputation (Mean/Mode) successful")
            
            # Generate Summary
            summary = self._generate_summary(trace, final_strategy, total_missing)
            
            # 4. Upload to Data Service and return
            # 4. Upload to Data Service and return
            return self._upload_and_return(
                df=imputed_df,
                user_id=user_id,
                cells_imputed=total_missing,
                missing_before={k: int(v) for k, v in missing_before.items() if v > 0},
                message=f"Imputation complete using '{final_strategy}' strategy",
                summary=summary,
                trace=trace,
                strategy=final_strategy
            )
            
        except Exception as e:
            logger.error(f"Imputation process failed: {e}")
            
            # Ultimate Fallback
            if 'df' in locals() and df is not None:
                trace.append(f"CRITICAL: {e}. Fallback to Dropping Missing Values.")
                
                try:
                    # Fallback 1: Drop Missing
                    imputed_df = df.dropna()
                    final_strategy = "drop_missing_fallback"
                    
                    if imputed_df.empty:
                        # Fallback 2: Original Data
                        trace.append("Dropping resulted in empty df. Reverting to Original Data.")
                        imputed_df = df
                        final_strategy = "original_data_fallback"
                        
                    return self._upload_and_return(
                        df=imputed_df,
                        user_id=user_id,
                        cells_imputed=0,
                        missing_before=locals().get('missing_before', {}),
                        message=f"Imputation fallback: {final_strategy}",
                        summary=f"Imputation failed ({e}). Reverted to {final_strategy}.",
                        trace=trace,
                        strategy=final_strategy
                    )
                except Exception as inner_e:
                     raise ValueError(f"Imputation and fallback failed: {e} -> {inner_e}")
            else:
                raise ValueError(f"Imputation process failed (No Data): {e}")

    def _simple_impute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Simple fallback imputation: mean for numeric, mode for categorical"""
        imputed = df.copy()
        for col in imputed.columns:
            if imputed[col].isna().any():
                if pd.api.types.is_numeric_dtype(imputed[col]):
                    imputed[col].fillna(imputed[col].mean(), inplace=True)
                else:
                    mode = imputed[col].mode()
                    if len(mode) > 0:
                        imputed[col].fillna(mode[0], inplace=True)
        return imputed

    def _upload_and_return(
        self,
        df: pd.DataFrame,
        user_id: str,
        cells_imputed: int,
        missing_before: Dict[str, int],
        message: str,
        summary: str,
        trace: list,
        strategy: str
    ) -> Dict[str, Any]:
        """Upload dataframe to Data Service and return response for orchestrator"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": "imputed_data.csv"
                },
                timeout=120
            )
            result = response.json()
            
            logger.info(f"Uploaded imputed dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "cells_imputed": cells_imputed,
                "missing_before": missing_before,
                "message": message,
                "summary": summary,
                "trace": trace,
                "strategy_used": strategy,
                "revolutionary_context": "Imputation ensures data integrity by intelligently recovering lost information."
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload imputed data: {e}")
            raise ValueError(f"Failed to upload imputed data: {e}")
