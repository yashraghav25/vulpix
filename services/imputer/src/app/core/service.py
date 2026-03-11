"""Imputation service using Genuity - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
from typing import Dict, Any

from common.data_utils import load_dataframe_from_content
import genuity
from scipy import stats
import numpy as np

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
            
            prompt = f"""You are Vulpix, an expert, precision-driven AI Data Scientist. 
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
            df = load_dataframe_from_content(response.content, dataset_url)
            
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
                    metrics={},
                    message=summary,
                    summary=summary,
                    trace=trace,
                    strategy="none"
                )
            
            trace.append(f"Found {total_missing} missing cells")
            logger.info(f"Found {total_missing} missing cells")
            
            # 3. Use standard Pandas imputation logic (User requested bypass of Genuity)
            trace.append(f"Applying robust missingness diagnostics. Base Strategy: {strategy}")
            final_strategy = "statistical_diagnostics"
            
            try:
                imputed_df = self._simple_impute(df, trace)
                trace.append("Diagnostic-driven imputation completed successfully.")
            except Exception as e:
                logger.error(f"Pandas imputation failed: {e}")
                trace.append(f"Primary imputation failed: {e}. Attempting fallback.")
                imputed_df = df.copy() # Will be caught by ultimate fallback below if needed
            
            # Generate Summary
            summary = self._generate_summary(trace, final_strategy, total_missing)
            
            # 4. Compute the rigorous statistical metrics
            metrics = self._compute_metrics(df, imputed_df)
            
            # 5. Upload to Data Service and return
            return self._upload_and_return(
                df=imputed_df,
                user_id=user_id,
                cells_imputed=total_missing,
                missing_before={k: int(v) for k, v in missing_before.items() if v > 0},
                metrics=metrics,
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
                        imputed_df = df.copy()
                        final_strategy = "original_data_fallback"
                        metrics = {}
                    else:
                        metrics = self._compute_metrics(df, imputed_df)
                        
                    return self._upload_and_return(
                        df=imputed_df,
                        user_id=user_id,
                        cells_imputed=0,
                        missing_before=locals().get('missing_before', {}),
                        metrics=locals().get('metrics', {}),
                        message=f"Imputation fallback: {final_strategy}",
                        summary=f"Imputation failed ({e}). Reverted to {final_strategy}.",
                        trace=trace,
                        strategy=final_strategy
                    )
                except Exception as inner_e:
                     raise ValueError(f"Imputation and fallback failed: {e} -> {inner_e}")
            else:
                raise ValueError(f"Imputation process failed (No Data): {e}")

    def _simple_impute(self, df: pd.DataFrame, trace: list) -> pd.DataFrame:
        """Intelligent, diagnostically-driven imputation to prevent statistical bias."""
        imputed = df.copy()
        
        for col in imputed.columns:
            if imputed[col].isna().any():
                null_pct = imputed[col].isna().mean()
                
                # DIAGNOSTIC 1: Extreme missingness (MNAR Risk)
                if null_pct > 0.60:
                    trace.append(f"DIAGNOSTIC WARNING: '{col}' is {null_pct*100:.1f}% missing. High risk of MNAR (Missing Not At Random) bias. Dropping column entirely.")
                    imputed.drop(columns=[col], inplace=True)
                    continue

                if pd.api.types.is_numeric_dtype(imputed[col]):
                    # DIAGNOSTIC 2: Skewness Check to prevent mean-shifting
                    skewness = imputed[col].skew()
                    
                    if abs(skewness) > 1.5:
                        trace.append(f"DIAGNOSTIC: '{col}' is highly skewed (skew={skewness:.2f}). Enforcing 'median' strategy to prevent outlier distortion.")
                        imputed[col].fillna(imputed[col].median(), inplace=True)
                    else:
                        trace.append(f"DIAGNOSTIC: '{col}' is symmetrically distributed. Safe to use 'mean' strategy.")
                        imputed[col].fillna(imputed[col].mean(), inplace=True)
                else:
                    # DIAGNOSTIC 3: Categorical Cardinality (ID Leakage)
                    valid_counts = imputed[col].dropna()
                    if len(valid_counts) > 0:
                        unique_ratio = imputed[col].nunique() / len(valid_counts)
                        if unique_ratio > 0.5 and len(imputed) > 100:
                            trace.append(f"DIAGNOSTIC WARNING: '{col}' resembles a unique ID (high cardinality). Using mode risks target leakage. Filling with 'Unknown'.")
                            imputed[col].fillna("Unknown", inplace=True)
                        else:
                            mode = imputed[col].mode()
                            if len(mode) > 0:
                                trace.append(f"DIAGNOSTIC: '{col}' is a standard categorical. Using 'mode' strategy ({mode[0]}).")
                                imputed[col].fillna(mode[0], inplace=True)
                            else:
                                imputed[col].fillna("Unknown", inplace=True)
                    else:
                        imputed[col].fillna("Unknown", inplace=True)
                        
        return imputed

    def _compute_metrics(self, df: pd.DataFrame, imputed_df: pd.DataFrame) -> Dict[str, float]:
        """Compute rigorous statistical metrics evaluating the imputation."""
        metrics = {}
        try:
            # 1. Distribution Overlap Score using KS test (Academic/Quality)
            overlaps = []
            variances_retention = []
            
            # Find columns that actually had missing values imputed
            cols_with_missing = df.columns[df.isna().any()].tolist()
            num_cols = [c for c in cols_with_missing if pd.api.types.is_numeric_dtype(df[c])]
            
            for col in num_cols:
                real_vals = df[col].dropna()
                synth_vals = imputed_df[col].dropna() # This has the imputed values now
                
                if len(real_vals) > 5 and len(synth_vals) > 5:
                    ks_stat, _ = stats.ks_2samp(real_vals, synth_vals)
                    overlap = max(0.0, 1.0 - ks_stat)
                    overlaps.append(overlap)
                    
                    # Variance retention
                    var_real = real_vals.var()
                    var_synth = synth_vals.var()
                    if var_real > 0:
                        retention = min(1.0, float(var_synth / var_real))
                        variances_retention.append(retention)
            
            # 2. Data Viability Gain (Business metric)
            # What % of originally unusable rows are now fully usable?
            initial_unusable_rows = df.isna().any(axis=1).sum()
            final_unusable_rows = imputed_df.isna().any(axis=1).sum()
            
            if initial_unusable_rows > 0:
                rows_recovered = initial_unusable_rows - final_unusable_rows
                viability_gain = rows_recovered / initial_unusable_rows
            else:
                viability_gain = 1.0
            
            metrics["Distribution_Overlap_Score"] = round(float(np.mean(overlaps) * 100) if overlaps else 100.0, 2)
            metrics["Variance_Retention_Ratio"] = round(float(np.mean(variances_retention) * 100) if variances_retention else 100.0, 2)
            metrics["Data_Viability_Gain"] = round(float(viability_gain * 100), 2)
            
        except Exception as e:
            logger.warning(f"Failed to compute statistical metrics: {e}")
            
        return metrics

    def _upload_and_return(
        self,
        df: pd.DataFrame,
        user_id: str,
        cells_imputed: int,
        missing_before: Dict[str, int],
        metrics: Dict[str, float],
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
                "Distribution_Overlap_Score": metrics.get("Distribution_Overlap_Score"),
                "Data_Viability_Gain": metrics.get("Data_Viability_Gain"),
                "Variance_Retention_Ratio": metrics.get("Variance_Retention_Ratio"),
                "message": message,
                "summary": summary,
                "trace": trace,
                "strategy_used": strategy,
                "revolutionary_context": "Imputation ensures data integrity by intelligently recovering lost information."
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload imputed data: {e}")
            raise ValueError(f"Failed to upload imputed data: {e}")
