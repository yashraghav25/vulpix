"""Imputation service using Genuity"""
import os
import sys
import uuid
import pandas as pd
from typing import Dict, Any, Optional
from pathlib import Path

# Add libs to path imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage
import genuity

from ..models.schemas import ImputeRequest

class ImputerService:
    """Missing value imputation using Genuity"""
    
    def __init__(self):
        """Initialize service"""
        self.storage = get_storage()
        
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if license_key:
            try:
                genuity.activate_license(license_key)
            except Exception:
                pass
        
    def impute_missing_values(self, request: ImputeRequest) -> Dict[str, Any]:
        """
        Impute missing values using Genuity TabularPreprocessor
        """
        # Load dataset
        try:
            df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.parquet")
        except Exception:
            raise ValueError(f"Dataset {request.dataset_id} not found")
        
        # Record missing values before imputation
        missing_before = df.isna().sum().to_dict()
        missing_mask = df.isna()
        
        if missing_mask.sum().sum() == 0:
            return {
                'original_dataset_id': request.dataset_id,
                'imputed_dataset_id': request.dataset_id, # No change
                'cells_imputed': 0,
                'missing_before': {},
                'message': "No missing values found"
            }
        
        # Use Genuity preprocessor with imputation
        preprocessor = genuity.TabularPreprocessor(
            imputation_strategy=request.strategy,
            verbose=False
        )
        
        result = preprocessor.fit_transform(df)
        preprocessed_df = result['preprocessed']
        
        # Use postprocessor to get back to original space
        postprocessor = genuity.TabularPostprocessor(
            preprocessor_object=preprocessor
        )
        try:
             imputed_df = postprocessor.inverse_transform_modified_data(preprocessed_df)
        except AttributeError:
             # Fallback if method named differently in this version of lib
             imputed_df = postprocessor.inverse_transform(preprocessed_df)
        
        # Generate new dataset ID
        imputed_dataset_id = str(uuid.uuid4())
        
        # Store imputed dataset
        self.storage.save_dataframe(imputed_df, f"datasets/{imputed_dataset_id}/data.parquet")
        
        # Compute stats
        cells_imputed = missing_mask.sum().sum()
        
        return {
            'original_dataset_id': request.dataset_id,
            'imputed_dataset_id': imputed_dataset_id,
            'cells_imputed': int(cells_imputed),
            'missing_before': {k: int(v) for k, v in missing_before.items() if v > 0},
            'message': "Imputation successful"
        }
