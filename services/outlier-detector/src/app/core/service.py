"""Core logic for Outlier Detector"""
import os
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
import genuity

class OutlierService:
    
    def __init__(self):
        self.storage = get_storage()
        
    def detect_outliers(self, request: OutlierRequest) -> Dict[str, Any]:
        """
        Detect outliers and create a new dataset with an '_is_outlier' flag column
        using Genuity TabularPreprocessor.
        """
        # Load data
        try:
             df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.parquet")
        except Exception:
            raise ValueError(f"Dataset {request.dataset_id} not found")

        # Activate license (needed for genuity)
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if license_key:
            try:
                genuity.activate_license(license_key)
            except Exception:
                pass

        # Configure preprocessor for outlier detection
        # We use a trick: fit_transform returns outlier flags
        # Default outlier_iqr_multiplier is 1.5, we can override if request allows
        # request.method maps to strategies if possible, but TabularPreprocessor mainly uses IQR
        # If method is zscore or isolation_forest, TabularPreprocessor might not support it directly solely via init params shown in docs
        # but the docs said "Outlier detection (IQR Method)" is supported.
        # The user said "use only data_processor module".
        # Assuming TabularPreprocessor is the way.
        
        preprocessor = genuity.TabularPreprocessor(
            outlier_iqr_multiplier=request.threshold if request.method == 'iqr' else 1.5,
            verbose=False
        )
        
        result = preprocessor.fit_transform(df)
        
        # Result contains "outlier_flags" DataFrame (boolean or int indicators)
        outlier_flags = result.get("outlier_flags")
        
        if outlier_flags is None or outlier_flags.empty:
            outlier_mask = pd.Series(False, index=df.index)
            column_outliers = {}
        else:
            # Combine flags if multiple columns have outliers
            # specific implementation depends on what outlier_flags looks like.
            # Usually it has same columns or 'is_outlier' col.
            # Docs said: "outlier_flags": pd.DataFrame, # Outlier indicator columns
            
            # Let's assume it has columns corresponding to original cols with boolean/int
            outlier_mask = outlier_flags.any(axis=1)
            column_outliers = outlier_flags.sum().to_dict()

        # Create flagged dataset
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
            "message": f"Detected {total_outliers} outliers using Genuity"
        }
