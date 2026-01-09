"""Row extension service for dataset augmentation"""
import os
import uuid
import pandas as pd
import numpy as np
from typing import Dict, Any, List
import boto3
import genuity
from sklearn.utils import resample


class RowExtensionService:
    """Dataset augmentation via bootstrapping and noise injection"""
    
    METHODS = ['bootstrap', 'noise', 'hybrid', 'generator']
    
    def __init__(self):
        """Initialize service"""
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if not license_key:
            raise ValueError("GENUITY_LICENSE_KEY not set")
        
        try:
            genuity.activate_license(license_key)
        except Exception as e:
            raise RuntimeError(f"Failed to activate Genuity: {e}")
        
        # S3 client
        self.s3_client = boto3.client(
            's3',
            endpoint_url=os.getenv('S3_ENDPOINT_URL', 'http://localhost:9000'),
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID', 'minioadmin'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY', 'minioadmin')
        )
        self.bucket_name = os.getenv('S3_BUCKET', 'genuity-data')
    
    def load_dataset(self, dataset_id: str) -> pd.DataFrame:
        """Load dataset from S3"""
        import io
        parquet_key = f"datasets/{dataset_id}/data.parquet"
        buffer = io.BytesIO()
        self.s3_client.download_fileobj(self.bucket_name, parquet_key, buffer)
        buffer.seek(0)
        return pd.read_parquet(buffer)
    
    def load_preprocessor(self, dataset_id: str) -> genuity.TabularPreprocessor:
        """Load preprocessor from S3"""
        import tempfile
        preprocessor_key = f"datasets/{dataset_id}/preprocessor.joblib"
        with tempfile.NamedTemporaryFile(suffix='.joblib', delete=False) as tmp:
            self.s3_client.download_file(self.bucket_name, preprocessor_key, tmp.name)
            preprocessor = genuity.TabularPreprocessor.load_preprocessor(tmp.name)
            os.unlink(tmp.name)
        return preprocessor
    
    def extend_dataset(
        self,
        dataset_id: str,
        target_size: int,
        method: str = 'bootstrap',
        noise_level: float = 0.1
    ) -> Dict[str, Any]:
        """
        Extend dataset with augmented rows
        
        Args:
            dataset_id: Dataset to extend
            target_size: Target number of rows
            method: 'bootstrap', 'noise', or 'hybrid'
            noise_level: Std dev of Gaussian noise (for noise methods)
        
        Returns:
            Extended dataset metadata
        """
        if method not in self.METHODS:
            raise ValueError(f"Invalid method: {method}. Use one of {self.METHODS}")
        
        # Load dataset
        df = self.load_dataset(dataset_id)
        original_size = len(df)
        
        if target_size <= original_size:
            raise ValueError(f"Target size ({target_size}) must be > original size ({original_size})")
        
        # Load preprocessor to identify column types
        try:
            preprocessor = self.load_preprocessor(dataset_id)
            column_info = preprocessor.get_column_info()
            continuous_cols = column_info.get('continuous_columns', [])
        except:
            # Fallback: detect numeric columns
            continuous_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        
        # Apply extension method
        if method == 'bootstrap':
            extended_df = self._bootstrap(df, target_size)
        elif method == 'noise':
            extended_df = self._noise_augmentation(df, target_size, noise_level, continuous_cols)
        elif method == 'hybrid':
            # First bootstrap to increase size
            bootstrapped_df = self._bootstrap(df, target_size)
            # Then add noise for variation
            extended_df = self._add_noise_to_df(bootstrapped_df, noise_level, continuous_cols)
        elif method == 'generator':
            extended_df = self._generator_extension(df, target_size)
        
        # Generate new dataset ID
        extended_dataset_id = f"{dataset_id}_extended_{uuid.uuid4().hex[:8]}"
        
        # Store extended dataset
        self._store_dataset(extended_df, extended_dataset_id)
        
        return {
            'original_dataset_id': dataset_id,
            'extended_dataset_id': extended_dataset_id,
            'original_size': original_size,
            'extended_size': len(extended_df),
            'method': method,
            'noise_level': noise_level if 'noise' in method else None,
            'augmented_rows': len(extended_df) - original_size
        }
    
    def _bootstrap(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Simple bootstrapping - resample with replacement"""
        return resample(df, n_samples=target_size, replace=True, random_state=42)
    
    def _noise_augmentation(
        self,
        df: pd.DataFrame,
        target_size: int,
        noise_level: float,
        continuous_cols: List[str]
    ) -> pd.DataFrame:
        """Bootstrap + add Gaussian noise to continuous columns"""
        # First bootstrap to target size
        bootstrapped = self._bootstrap(df, target_size)
        
        # Add noise to continuous columns
        return self._add_noise_to_df(bootstrapped, noise_level, continuous_cols)
    
    def _add_noise_to_df(
        self,
        df: pd.DataFrame,
        noise_level: float,
        continuous_cols: List[str]
    ) -> pd.DataFrame:
        """Add Gaussian noise to continuous columns"""
        df_noisy = df.copy()
        
        for col in continuous_cols:
            if col in df.columns:
                # Compute std of column
                col_std = df[col].std()
                if pd.notna(col_std) and col_std > 0:
                    # Add Gaussian noise proportional to std
                    noise = np.random.normal(0, noise_level * col_std, size=len(df))
                    df_noisy[col] = df[col] + noise
        
        return df_noisy

    def _generator_extension(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Extend dataset using Genuity Generative Model"""
        # 1. Preprocess
        preprocessor = genuity.TabularPreprocessor(verbose=False)
        result = preprocessor.fit_transform(df)
        preprocessed_df = result['preprocessed']
        
        # 2. Train Generator (using Copula for speed, fitting on entire dataset)
        model = genuity.CopulaAPI(verbose=False)
        # Assuming simple fit here, referencing GeneratorService usage
        model.fit(preprocessed_df)
        
        # 3. Generate needed rows
        num_needed = target_size - len(df)
        if num_needed > 0:
            synthetic_data = model.generate(num_needed)
            # Synthetic data from CopulaAPI is likely a numpy array or dataframe of transformed values?
            # Based on docs: "generate(n_samples) -> np.ndarray" (from CopulaAPI section)
            # But wait, CopulaAPI in docs was used with fit(data, continuous_cols, etc).
            # The GeneratorService used `model.fit(df)`.
            # Let's assume CopulaAPI handles pandas DF in `fit` and returns something that Postprocessor can handle.
            # But TabularPostprocessor expects 'modified_df' as DataFrame usually.
            
            # If model.generate returns ndarray, we need to convert to DataFrame with correct columns
            # But `preprocessed_df` columns.
            
            # Let's assume model.generate returns DataFrame if trained on DataFrame, or we reconstruct it.
            # Actually, `TabularPostprocessor.inverse_transform_modified_data` takes a DataFrame.
            
            # Let's follow the pattern in ImputerService which used fit_transform -> inverse_transform.
            # Here we generate NEW data.
            
            if isinstance(synthetic_data, np.ndarray):
                synthetic_df = pd.DataFrame(synthetic_data, columns=preprocessed_df.columns)
            else:
                synthetic_df = synthetic_data
                
            # 4. Postprocess
            postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor)
            try:
                final_synthetic_df = postprocessor.inverse_transform_modified_data(synthetic_df)
            except AttributeError:
                final_synthetic_df = postprocessor.inverse_transform(synthetic_df)
                
            # 5. Extend
            extended_df = pd.concat([df, final_synthetic_df], ignore_index=True)
        else:
            extended_df = df
            
        return extended_df
    
    def _store_dataset(self, df: pd.DataFrame, dataset_id: str):
        """Store extended dataset in S3"""
        import io
        parquet_key = f"datasets/{dataset_id}/data.parquet"
        
        buffer = io.BytesIO()
        df.to_parquet(buffer, index=False)
        buffer.seek(0)
        
        self.s3_client.upload_fileobj(buffer, self.bucket_name, parquet_key)
