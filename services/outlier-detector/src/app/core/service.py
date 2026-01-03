"""Core logic for Outlier Detector"""
import uuid
import sys
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

from ..models.schemas import OutlierRequest

class OutlierService:
    
    def __init__(self):
        self.storage = get_storage()
        
    def detect_outliers(self, request: OutlierRequest) -> Dict[str, Any]:
        """
        Detect outliers and create a new dataset with an '_is_outlier' flag column.
        """
        # Load data
        try:
             df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.parquet")
        except Exception:
            raise ValueError(f"Dataset {request.dataset_id} not found")

        # Select columns
        if request.columns:
            cols_to_check = [c for c in request.columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        else:
            cols_to_check = df.select_dtypes(include=[np.number]).columns.tolist()
            
        if not cols_to_check:
            raise ValueError("No numeric columns found for outlier detection")
            
        # Initialize mask
        outlier_mask = pd.Series(False, index=df.index)
        column_outliers = {}
        
        if request.method == "iqr":
            for col in cols_to_check:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower = Q1 - (request.threshold * IQR)
                upper = Q3 + (request.threshold * IQR)
                
                col_mask = (df[col] < lower) | (df[col] > upper)
                outlier_mask |= col_mask
                column_outliers[col] = int(col_mask.sum())
                
        elif request.method == "zscore":
            for col in cols_to_check:
                mean = df[col].mean()
                std = df[col].std()
                if std > 0:
                    z_scores = ((df[col] - mean) / std).abs()
                    col_mask = z_scores > request.threshold
                    outlier_mask |= col_mask
                    column_outliers[col] = int(col_mask.sum())
                    
        elif request.method == "isolation_forest":
            from sklearn.ensemble import IsolationForest
            # Handle missing values for sklearn
            data = df[cols_to_check].fillna(df[cols_to_check].mean())
            clf = IsolationForest(random_state=42, contamination='auto')
            preds = clf.fit_predict(data)
            # -1 is outlier, 1 is inlier
            col_mask = (preds == -1)
            outlier_mask = pd.Series(col_mask, index=df.index)
            # IF is global, not per column difficult to attribute
            column_outliers["global_isolation_forest"] = int(col_mask.sum())
            
        # Create flagged dataset
        # We append a global flag, or maybe detailed flags?
        # Let's just append 'is_outlier' boolean
        flagged_df = df.copy()
        flagged_df['_is_outlier'] = outlier_mask
        
        new_id = str(uuid.uuid4())
        self.storage.save_dataframe(flagged_df, f"datasets/{new_id}/data.parquet")
        
        total_outliers = int(outlier_mask.sum())
        
        return {
            "dataset_id": request.dataset_id,
            "total_rows": len(df),
            "outlier_count": total_outliers,
            "outlier_percentage": round((total_outliers / len(df)) * 100, 2),
            "outliers_by_column": column_outliers,
            "flagged_dataset_id": new_id,
            "message": f"Detected {total_outliers} outliers using {request.method}"
        }
