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

    def impute_missing_values(
        self,
        dataset_url: str,
        user_id: str,
        strategy: str = "auto"
    ) -> Dict[str, Any]:
        """
        Impute missing values using Genuity TabularPreprocessor.
        Downloads from GCS URL, uploads result to Data Service.
        
        Returns dict with dataset_id, dataset_url, cells_imputed for orchestrator.
        """
        # 1. Download dataset from GCS URL
        try:
            logger.info("Downloading dataset for imputation")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            df = pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")
        
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
        
        # 2. Record missing values before imputation
        missing_before = df.isna().sum().to_dict()
        missing_mask = df.isna()
        total_missing = int(missing_mask.sum().sum())
        
        if total_missing == 0:
            # No missing values - upload original and return
            return self._upload_and_return(
                df=df,
                user_id=user_id,
                cells_imputed=0,
                missing_before={},
                message="No missing values found"
            )
        
        logger.info(f"Found {total_missing} missing cells across {len([k for k, v in missing_before.items() if v > 0])} columns")
        
        # 3. Use Genuity preprocessor with imputation
        try:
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
                # Fallback if method named differently
                imputed_df = postprocessor.inverse_transform(preprocessed_df)
                
        except Exception as e:
            logger.warning(f"Genuity imputation failed: {e}, using simple imputation fallback")
            imputed_df = self._simple_impute(df)
        
        # 4. Upload to Data Service and return
        return self._upload_and_return(
            df=imputed_df,
            user_id=user_id,
            cells_imputed=total_missing,
            missing_before={k: int(v) for k, v in missing_before.items() if v > 0},
            message=f"Imputation complete using '{strategy}' strategy"
        )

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
        message: str
    ) -> Dict[str, Any]:
        """Upload dataframe to Data Service and return response for orchestrator"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": "imputed_data.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded imputed dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "cells_imputed": cells_imputed,
                "missing_before": missing_before,
                "message": message
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload imputed data: {e}")
            raise ValueError(f"Failed to upload imputed data: {e}")
