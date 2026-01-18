"""Outlier Detector Service - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from scipy import stats

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class OutlierService:
    """Outlier detection and handling - uses GCS URLs and Data Service"""
    
    METHODS = ["iqr", "zscore", "isolation_forest"]
    ACTIONS = ["flag", "remove", "cap"]
    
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
        # 1. Download dataset
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
        
        # 2. Select numeric columns
        if columns:
            numeric_cols = [c for c in columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        else:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        
        if not numeric_cols:
            raise ValueError("No numeric columns found for outlier detection")
        
        logger.info(f"Analyzing {len(numeric_cols)} numeric columns: {numeric_cols}")
        
        # 3. Detect outliers
        outlier_mask = pd.DataFrame(False, index=df.index, columns=numeric_cols)
        
        for col in numeric_cols:
            col_data = df[col].dropna()
            
            if method == "iqr":
                outlier_mask[col] = self._detect_iqr(df[col], threshold)
            elif method == "zscore":
                outlier_mask[col] = self._detect_zscore(df[col], threshold if threshold else 3.0)
            elif method == "isolation_forest":
                outlier_mask[col] = self._detect_isolation_forest(df[col])
            else:
                # Default to IQR
                outlier_mask[col] = self._detect_iqr(df[col], threshold)
        
        # 4. Combine outlier flags
        is_outlier = outlier_mask.any(axis=1)
        outlier_count = int(is_outlier.sum())
        outliers_by_column = outlier_mask.sum().to_dict()
        outliers_by_column = {k: int(v) for k, v in outliers_by_column.items()}
        
        logger.info(f"Found {outlier_count} outliers using {method} method")
        
        # 5. Apply action
        result_df, action_taken = self._apply_action(df, is_outlier, outlier_mask, action, numeric_cols)
        
        # 6. Upload to Data Service
        return self._upload_result(
            df=result_df,
            user_id=user_id,
            method=method,
            outlier_count=outlier_count,
            total_rows=len(df),
            outliers_by_column=outliers_by_column,
            action_taken=action_taken
        )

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

    def _detect_isolation_forest(self, series: pd.Series) -> pd.Series:
        """Detect outliers using Isolation Forest"""
        try:
            from sklearn.ensemble import IsolationForest
            
            valid_data = series.dropna().values.reshape(-1, 1)
            if len(valid_data) < 10:
                return pd.Series(False, index=series.index)
            
            clf = IsolationForest(contamination=0.1, random_state=42)
            predictions = clf.fit_predict(valid_data)
            
            mask = pd.Series(False, index=series.index)
            mask.loc[series.dropna().index] = predictions == -1
            return mask
            
        except Exception as e:
            logger.warning(f"Isolation Forest failed: {e}, falling back to IQR")
            return self._detect_iqr(series)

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
        action_taken: str
    ) -> Dict[str, Any]:
        """Upload result to Data Service"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"outliers_{method}_processed.csv"
                },
                timeout=120
            )
            response.raise_for_status()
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
                "action_taken": action_taken,
                "message": f"Detected {outlier_count} outliers ({outlier_pct}%) using {method}. {action_taken}"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")
