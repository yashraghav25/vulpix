"""Row Extension Service - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from sklearn.utils import resample

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class RowExtensionService:
    """Dataset augmentation - uses GCS URLs and Data Service"""
    
    METHODS = ['bootstrap', 'noise', 'hybrid', 'generator']
    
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

    def extend_dataset(
        self,
        dataset_url: str,
        user_id: str,
        target_size: Optional[int] = None,
        method: str = 'bootstrap',
        noise_level: float = 0.1
    ) -> Dict[str, Any]:
        """
        Extend dataset by generating additional rows.
        Downloads from GCS URL, extends, uploads to Data Service.
        
        Methods:
        - bootstrap: Resample with replacement
        - noise: Bootstrap + Gaussian noise on numeric columns
        - hybrid: Bootstrap with noise injection
        - generator: Use Genuity generative model (if available)
        
        Returns dataset_id and dataset_url for orchestrator.
        """
        if method not in self.METHODS:
            raise ValueError(f"Invalid method: {method}. Use one of {self.METHODS}")
        
        # 1. Download dataset
        df = self._download_dataset(dataset_url)
        original_size = len(df)
        logger.info(f"Loaded dataset: {original_size} rows, {len(df.columns)} columns")
        
        # 2. Determine target size
        if target_size is None:
            target_size = original_size * 2  # Default: double the dataset
        
        if target_size <= original_size:
            raise ValueError(f"Target size ({target_size}) must be > original size ({original_size})")
        
        # 3. Identify numeric columns for noise methods
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        
        # 4. Extend dataset
        if method == 'bootstrap':
            extended_df = self._bootstrap(df, target_size)
        elif method == 'noise':
            extended_df = self._noise_augmentation(df, target_size, noise_level, numeric_cols)
        elif method == 'hybrid':
            bootstrapped = self._bootstrap(df, target_size)
            extended_df = self._add_noise_to_df(bootstrapped, noise_level, numeric_cols)
        elif method == 'generator':
            extended_df = self._generator_extension(df, target_size)
        else:
            extended_df = self._bootstrap(df, target_size)
        
        extended_size = len(extended_df)
        rows_added = extended_size - original_size
        
        logger.info(f"Extended from {original_size} to {extended_size} rows using {method}")
        
        # 5. Upload to Data Service
        return self._upload_result(
            df=extended_df,
            user_id=user_id,
            method=method,
            original_size=original_size,
            extended_size=extended_size,
            rows_added=rows_added
        )

    def _bootstrap(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Simple bootstrapping - resample with replacement"""
        return resample(df, n_samples=target_size, replace=True, random_state=42)

    def _noise_augmentation(
        self,
        df: pd.DataFrame,
        target_size: int,
        noise_level: float,
        numeric_cols: List[str]
    ) -> pd.DataFrame:
        """Bootstrap + add Gaussian noise to continuous columns"""
        bootstrapped = self._bootstrap(df, target_size)
        return self._add_noise_to_df(bootstrapped, noise_level, numeric_cols)

    def _add_noise_to_df(
        self,
        df: pd.DataFrame,
        noise_level: float,
        numeric_cols: List[str]
    ) -> pd.DataFrame:
        """Add Gaussian noise to numeric columns"""
        df_noisy = df.copy()
        
        for col in numeric_cols:
            if col in df.columns:
                col_std = df[col].std()
                if pd.notna(col_std) and col_std > 0:
                    noise = np.random.normal(0, noise_level * col_std, size=len(df))
                    df_noisy[col] = df[col] + noise
        
        return df_noisy

    def _generator_extension(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Extend using Genuity generative model"""
        try:
            import genuity
            
            # Activate license
            key = os.getenv("GENUITY_LICENSE_KEY")
            if key:
                genuity.activate_license(key)
            
            # Preprocess
            preprocessor = genuity.TabularPreprocessor(verbose=False)
            result = preprocessor.fit_transform(df)
            preprocessed_df = result.get('preprocessed', df)
            
            # Train simple generator (Copula for speed)
            model = genuity.CopulaAPI(verbose=False)
            
            # Identify continuous columns
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            model.fit(preprocessed_df.values, continuous_columns=list(range(len(numeric_cols))))
            
            # Generate needed rows
            num_needed = target_size - len(df)
            if num_needed > 0:
                synthetic_data = model.generate(num_needed)
                
                if isinstance(synthetic_data, np.ndarray):
                    synthetic_df = pd.DataFrame(synthetic_data, columns=preprocessed_df.columns)
                else:
                    synthetic_df = synthetic_data
                
                # Postprocess
                postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor)
                try:
                    final_synthetic = postprocessor.inverse_transform_modified_data(synthetic_df)
                except AttributeError:
                    final_synthetic = postprocessor.inverse_transform(synthetic_df)
                
                extended_df = pd.concat([df, final_synthetic], ignore_index=True)
            else:
                extended_df = df
                
            return extended_df
            
        except Exception as e:
            logger.warning(f"Generator extension failed: {e}, falling back to bootstrap")
            return self._bootstrap(df, target_size)

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        method: str,
        original_size: int,
        extended_size: int,
        rows_added: int
    ) -> Dict[str, Any]:
        """Upload result to Data Service"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"extended_{method}_{extended_size}rows.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded extended dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "rows_added": rows_added,
                "original_size": original_size,
                "extended_size": extended_size,
                "method_used": method,
                "message": f"Extended dataset from {original_size} to {extended_size} rows (+{rows_added}) using {method}"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")
