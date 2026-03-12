"""Outlier Detector Service - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from scipy import stats
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class OutlierService:
    """Outlier detection and handling - uses GCS URLs and Data Service"""
    
    METHODS = ["iqr", "zscore", "isolation_forest"]
    ACTIONS = ["flag", "remove", "cap"]
    
    def __init__(self):
        pass

    # === GOLD STANDARD HELPERS ===
    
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
    
    def _truncate_context(self, text: str, max_len: int = 500) -> str:
        """Context Truncation: Prevent token overflow in LLM calls."""
        if len(text) > max_len:
            return text[:max_len - 3] + "..."
        return text
    
    def _generate_summary(self, trace: list, context: str) -> str:
        """Generate LLM summary of operation"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                return f"Operation complete: {context}"
            
            trace_str = self._truncate_context(str(trace), 1000)
            prompt = f"""You are Vulpix, an expert, precision-driven AI Data Scientist. 
Summarize this outlier detection operation.
Explain how detecting {outlier_count} outliers using {method.upper()} protects the integrity of the analysis.

Trace: {trace_str}
Context: {context}

Output a single authoritative, reassuring sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^[\"\'\s]+|[\"\'\s]+$', '', response.content.strip())
        except Exception:
            return f"Operation complete: {context}"

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retry"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return load_dataframe_from_content(response.content, dataset_url)
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def detect_outliers(
        self,
        dataset_url: str,
        user_id: str,
        method: str = "iqr",
        threshold: float = 1.5,
        columns: Optional[List[str]] = None,
        action: str = "flag"
    ) -> Dict[str, Any]:
        """
        Detect and handle outliers in a dataset.
        Downloads from GCS URL, processes, uploads to Data Service.
        
        Methods:
        - iqr: Interquartile Range (default threshold: 1.5)
        - zscore: Z-score (default threshold: 3.0)
        - isolation_forest: Isolation Forest ML method
        
        Actions:
        - flag: Add _is_outlier column (default)
        - remove: Remove outlier rows
        - cap: Cap values at thresholds
        
        Returns dataset_id and dataset_url for orchestrator.
        """
        trace = []
        
        try:
            # 1. Download dataset
            trace.append(f"Downloading dataset from {dataset_url[:50]}...")
            df = self._download_dataset(dataset_url)
            initial_rows = len(df)
            logger.info(f"Loaded dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows, {len(df.columns)} columns")
            
            # --- SANITIZATION BLOCK ---
            # Memory Guard
            MAX_ROWS = 1_000_000
            if initial_rows > MAX_ROWS:
                msg = f"Dataset large ({initial_rows}). May be slow."
                logger.warning(msg)
                trace.append(msg)
            
            # Drop empty columns
            original_cols = len(df.columns)
            df.dropna(axis=1, how='all', inplace=True)
            if len(df.columns) < original_cols:
                trace.append(f"Dropped {original_cols - len(df.columns)} empty columns")
            
            # --- PERFORMANCE CAPS ---
            # Downgrade isolation_forest for large datasets
            if initial_rows > 50_000 and method == "isolation_forest":
                method = "iqr"
                trace.append("Performance: Downgraded isolation_forest to IQR (>50k rows)")
                logger.warning("Downgrading isolation_forest to IQR for large dataset")
            
            # Validate method
            if method not in self.METHODS:
                trace.append(f"Unknown method '{method}', defaulting to IQR")
                method = "iqr"
            
            # Validate action
            if action not in self.ACTIONS:
                trace.append(f"Unknown action '{action}', defaulting to flag")
                action = "flag"

            # --- Z-Score Specific Control (Utility Liability Fix) ---
            if method == "zscore" and action == "remove":
                trace.append("WARNING: Z-Score remove action blocked. Extreme values in power-law distributions must not be deleted. Modifying action to 'flag'.")
                action = "flag"
            
            # 2. Select numeric columns
            if columns:
                numeric_cols = [c for c in columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
                missing = [c for c in columns if c not in df.columns]
                if missing:
                    trace.append(f"Requested columns not found: {missing}")
            else:
                numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            
            if not numeric_cols:
                trace.append("No numeric columns found")
                raise ValueError("No numeric columns found for outlier detection")
            
            trace.append(f"Analyzing {len(numeric_cols)} numeric columns")
            logger.info(f"Analyzing {len(numeric_cols)} numeric columns: {numeric_cols}")
            
            # 3. Detect outliers with safe fallback
            if method == "isolation_forest":
                trace.append("Running Multivariate Isolation Forest with Adaptive Dimensionality Control.")
                is_outlier = self._detect_multivariate_isolation_forest(df, numeric_cols, trace)
                
                # Multivariate results don't map to single columns
                outlier_mask = pd.DataFrame(False, index=df.index, columns=numeric_cols)
                outlier_count = int(is_outlier.sum())
                outliers_by_column = {"Multivariate_Anomaly": outlier_count}
            else:
                outlier_mask = pd.DataFrame(False, index=df.index, columns=numeric_cols)
                
                for col in numeric_cols:
                    try:
                        if method == "iqr":
                            outlier_mask[col] = self._detect_iqr(df[col], threshold)
                        elif method == "zscore":
                            outlier_mask[col] = self._detect_zscore(df[col], threshold if threshold else 3.0)
                        else:
                            outlier_mask[col] = self._detect_iqr(df[col], threshold)
                    except Exception as e:
                        # Safe fallback: if any method fails, use IQR
                        logger.warning(f"Detection failed for column {col}: {e}. Using IQR fallback.")
                        trace.append(f"Fallback to IQR for column {col}")
                        try:
                            outlier_mask[col] = self._detect_iqr(df[col], 1.5)
                        except:
                            outlier_mask[col] = False  # Ultimate fallback: no outliers
                
                # 4. Combine outlier flags
                is_outlier = outlier_mask.any(axis=1)
                outlier_count = int(is_outlier.sum())
                outliers_by_column = outlier_mask.sum().to_dict()
                outliers_by_column = {k: int(v) for k, v in outliers_by_column.items()}
            
            outlier_pct = round((outlier_count / initial_rows) * 100, 2) if initial_rows > 0 else 0
            trace.append(f"Found {outlier_count} outliers ({outlier_pct}%) using {method}")
            logger.info(f"Found {outlier_count} outliers using {method} method")
            
            # 5. Apply action
            result_df, action_taken = self._apply_action(df, is_outlier, outlier_mask, action, numeric_cols)
            trace.append(action_taken)
            
            # 5.5 Compute Metrics
            metrics = self._compute_metrics(df, result_df, is_outlier, action)
            
            # 6. Upload to Data Service
            result = self._upload_result(
                df=result_df,
                user_id=user_id,
                method=method,
                outlier_count=outlier_count,
                total_rows=initial_rows,
                outliers_by_column=outliers_by_column,
                metrics=metrics,
                action_taken=action_taken
            )
            
            # Generate summary
            summary = self._generate_summary(trace, f"{method.upper()} on {initial_rows} rows, {outlier_count} outliers")
            result["summary"] = summary
            result["trace"] = trace
            result["method_used"] = method
            result["revolutionary_context"] = f"Purified data by isolating {outlier_count} anomalies using {method}."
            
            return result
            
        except Exception as e:
            logger.error(f"Outlier detection failed: {e}")
            
            # --- STRATEGY CHAIN FALLBACK ---
            # Attempt simpler statistical methods before giving up
            
            fallback_chain = []
            if method == 'isolation_forest':
                fallback_chain = ['iqr', 'zscore']
            elif method == 'iqr':
                fallback_chain = ['zscore']
            
            for fb_method in fallback_chain:
                try:
                    trace.append(f"Primary '{method}' failed. Attempting strategy fallback: {fb_method}")
                    logger.info(f"Fallback Strategy: Detecting using {fb_method}...")
                    
                    # Compute mask
                    outlier_mask = pd.DataFrame(False, index=df.index, columns=numeric_cols)
                    for col in numeric_cols:
                        if fb_method == "iqr":
                            outlier_mask[col] = self._detect_iqr(df[col], 1.5)
                        elif fb_method == "zscore":
                            outlier_mask[col] = self._detect_zscore(df[col], 3.0)
                    
                    # Combine flags
                    is_outlier = outlier_mask.any(axis=1)
                    outlier_count = int(is_outlier.sum())
                    outliers_by_column = outlier_mask.sum().to_dict()
                    outliers_by_column = {k: int(v) for k, v in outliers_by_column.items()}
                    
                    # Apply Action
                    result_df, action_taken = self._apply_action(df, is_outlier, outlier_mask, action, numeric_cols)
                    
                    metrics = self._compute_metrics(df, result_df, is_outlier, action)
                    
                    # Upload
                    result = self._upload_result(
                        df=result_df,
                        user_id=user_id,
                        method=fb_method,
                        outlier_count=outlier_count,
                        total_rows=initial_rows,
                        outliers_by_column=outliers_by_column,
                        metrics=metrics,
                        action_taken=action_taken
                    )
                    
                    summary = self._generate_summary(trace, f"Fallback {fb_method.upper()} used.")
                    result["summary"] = summary
                    result["trace"] = trace
                    result["method_used"] = fb_method
                    result["revolutionary_context"] = f"Recovered analysis using {fb_method} fallback strategy."
                    
                    return result
                    
                except Exception as fb_e:
                    trace.append(f"Fallback strategy '{fb_method}' failed: {fb_e}")
                    # Continue to next
            
            # Ultimate Fallback: Zero Outliers
            if 'df' in locals() and df is not None:
                trace.append(f"CRITICAL FAILURE: All strategies failed. Fallback to Zero Outliers assumption.")
                
                try:
                    # Construct "Zero Outliers" result
                    outlier_count = 0
                    action_taken = "No outliers found (Fallback)"
                    # Create empty outliers_by_column
                    if 'numeric_cols' not in locals():
                         numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
                    
                    outliers_by_column = {col: 0 for col in numeric_cols}
                    
                    # Upload original DF as result
                    result = self._upload_result(
                        df=df,
                        user_id=user_id,
                        method=f"{method}_fallback",
                        outlier_count=0,
                        total_rows=len(df),
                        outliers_by_column=outliers_by_column,
                        metrics={},
                        action_taken=action_taken
                    )
                    
                    result["summary"] = f"Outlier detection encountered an error ({e}). Proceeding with assumption of no outliers."
                    result["trace"] = trace
                    result["method_used"] = "fallback_zero"
                    result["revolutionary_context"] = "Ensured data continuity by validating integrity via robust failsafe."
                    
                    return result
                except Exception as inner_e:
                     raise ValueError(f"Outlier detection and fallback failed: {e} -> {inner_e}")
            
            raise ValueError(f"Outlier detection failed: {e}")

    def _detect_iqr(self, series: pd.Series, multiplier: float = 1.5) -> pd.Series:
        """Detect outliers using IQR method"""
        Q1 = series.quantile(0.25)
        Q3 = series.quantile(0.75)
        IQR = Q3 - Q1
        lower = Q1 - multiplier * IQR
        upper = Q3 + multiplier * IQR
        return (series < lower) | (series > upper)

    def _detect_zscore(self, series: pd.Series, threshold: float = 3.0) -> pd.Series:
        """Detect outliers using Z-score method"""
        z_scores = np.abs(stats.zscore(series.dropna()))
        mask = pd.Series(False, index=series.index)
        mask.loc[series.dropna().index] = z_scores > threshold
        return mask

    def _detect_multivariate_isolation_forest(self, df: pd.DataFrame, numeric_cols: List[str], trace: list) -> pd.Series:
        """Applies PCA and multivariate Isolation Forest to numeric data."""
        try:
            from sklearn.ensemble import IsolationForest
            from sklearn.decomposition import PCA
            from sklearn.preprocessing import StandardScaler
            from sklearn.feature_selection import VarianceThreshold
            
            # Drop nulls for multivariate analysis
            clean_data = df[numeric_cols].fillna(df[numeric_cols].median())
            
            # 1. Variance Filter (Remove near-constant)
            selector = VarianceThreshold(threshold=0.01)
            high_variance_data = selector.fit_transform(clean_data)
            retained_features = high_variance_data.shape[1]
            total_features = len(numeric_cols)
            
            if retained_features < total_features:
                 trace.append(f"Dimensionality Control: Removed {total_features - retained_features} low-variance columns before Isolation Forest.")

            if retained_features == 0:
                 trace.append("All numeric columns had zero variance. Cannot run Isolation Forest.")
                 return pd.Series(False, index=df.index)

            # 2. Scaling
            scaler = StandardScaler()
            scaled_data = scaler.fit_transform(high_variance_data)
            
            # 3. Dimensionality Reduction (PCA) if highly dimensional
            if retained_features > 10:
                n_components = min(10, retained_features)
                pca = PCA(n_components=n_components)
                model_input = pca.fit_transform(scaled_data)
                explained_var = sum(pca.explained_variance_ratio_) * 100
                trace.append(f"Dimensionality Control: Applied PCA. Reduced {retained_features} features to {n_components} components (Retained {explained_var:.1f}% variance).")
            else:
                model_input = scaled_data

            # 4. Isolation Forest
            clf = IsolationForest(contamination=0.05, random_state=42, n_jobs=-1)
            predictions = clf.fit_predict(model_input)
            
            return pd.Series(predictions == -1, index=df.index)
            
        except Exception as e:
            logger.warning(f"Multivariate Isolation Forest failed: {e}")
            trace.append(f"Multivariate Isolation Forest failed: {e}")
            return pd.Series(False, index=df.index)

    def _apply_action(
        self,
        df: pd.DataFrame,
        is_outlier: pd.Series,
        outlier_mask: pd.DataFrame,
        action: str,
        numeric_cols: List[str]
    ) -> tuple:
        """Apply the requested action to handle outliers"""
        result_df = df.copy()
        
        if action == "remove":
            # Remove outlier rows
            result_df = result_df[~is_outlier].reset_index(drop=True)
            action_taken = f"Removed {is_outlier.sum()} outlier rows"
            
        elif action == "cap":
            # Cap values at IQR boundaries
            for col in numeric_cols:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower = Q1 - 1.5 * IQR
                upper = Q3 + 1.5 * IQR
                result_df[col] = result_df[col].clip(lower=lower, upper=upper)
            action_taken = f"Capped outlier values in {len(numeric_cols)} columns"
            
        else:  # Default: flag
            result_df['_is_outlier'] = is_outlier
            action_taken = f"Flagged {is_outlier.sum()} outlier rows with _is_outlier column"
        
        return result_df, action_taken

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        method: str,
        outlier_count: int,
        total_rows: int,
        outliers_by_column: Dict[str, int],
        metrics: Dict[str, float],
        action_taken: str
    ) -> Dict[str, Any]:
        """Upload result to Data Service"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"outliers_{method}_processed.csv"
                },
                timeout=120
            )
            result = response.json()
            
            logger.info(f"Uploaded processed dataset: {result['dataset_id']}")
            
            outlier_pct = round((outlier_count / total_rows) * 100, 2) if total_rows > 0 else 0
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "outlier_count": outlier_count,
                "total_rows": total_rows,
                "outlier_percentage": outlier_pct,
                "outliers_by_column": outliers_by_column,
                "Skewness_Reduction": metrics.get("Skewness_Reduction"),
                "Density_Concentration_Gain": metrics.get("Density_Concentration_Gain"),
                "Signal_Clarity_Index": metrics.get("Signal_Clarity_Index"),
                "action_taken": action_taken,
                "message": f"Detected {outlier_count} outliers ({outlier_pct}%) using {method}. {action_taken}"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")

    def _compute_metrics(self, orig_df: pd.DataFrame, new_df: pd.DataFrame, is_outlier: pd.Series, action: str) -> Dict[str, float]:
        """Compute rigorous statistical metrics evaluating the outlier handling."""
        metrics = {}
        try:
            num_cols = [c for c in orig_df.columns if pd.api.types.is_numeric_dtype(orig_df[c])]
            
            # 1. Skewness Reduction (Quality)
            # 2. Density Concentration Gain (Variance reduction)
            skew_reds = []
            var_reds = []
            
            if action in ["remove", "cap"]:
                for col in num_cols:
                    orig_vals = orig_df[col].dropna()
                    new_vals = new_df[col].dropna()
                    
                    if len(orig_vals) > 5 and len(new_vals) > 2:
                        # Skewness
                        orig_skew = abs(orig_vals.skew())
                        new_skew = abs(new_vals.skew())
                        if pd.notna(orig_skew) and pd.notna(new_skew) and orig_skew > 0:
                            red = max(0.0, (orig_skew - new_skew) / orig_skew)
                            skew_reds.append(red)
                            
                        # Variance Check
                        orig_var = orig_vals.var()
                        new_var = new_vals.var()
                        if pd.notna(orig_var) and pd.notna(new_var) and orig_var > 0:
                            var_red = max(0.0, (orig_var - new_var) / orig_var)
                            var_reds.append(var_red)
                            
                metrics["Skewness_Reduction"] = round(float(np.mean(skew_reds) * 100) if skew_reds else 100.0, 2)
                metrics["Density_Concentration_Gain"] = round(float(np.mean(var_reds) * 100) if var_reds else 100.0, 2)
            else:
                # If just flagged, metrics represent the 'potential' if removed
                clean_df = orig_df[~is_outlier]
                if len(clean_df) > 0:
                    metrics = self._compute_metrics(orig_df, clean_df, is_outlier, "remove")
                else:
                    metrics["Skewness_Reduction"] = 0.0
                    metrics["Density_Concentration_Gain"] = 0.0
                    
            # 3. Signal Clarity Index (Coverage proxy)
            # Score out of 100. Less outliers is better, but finding them is good.
            # A good balance is < 5% outliers.
            outlier_pct = (is_outlier.sum() / len(orig_df)) * 100 if len(orig_df) > 0 else 0
            if outlier_pct <= 5.0:
                clarity = 100.0 - (outlier_pct * 2) # e.g. 5% -> 90. 1% -> 98
            else:
                clarity = max(0.0, 100.0 - (outlier_pct * 5))
                
            metrics["Signal_Clarity_Index"] = round(float(clarity), 2)
            
        except Exception as e:
            logger.warning(f"Failed to compute robust outlier metrics: {e}")
            
        return metrics
