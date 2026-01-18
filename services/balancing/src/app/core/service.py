"""Core business logic for Balancing Service - GCS URL Pattern"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class BalancingService:
    """Service for class balancing - uses GCS URLs"""

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL using requests for reliability"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def balance_dataset(
        self,
        dataset_url: str,
        user_id: str,
        target_column: str,
        strategy: str = "simple_oversample"
    ) -> Dict[str, Any]:
        """
        Balance dataset by downloading from URL and uploading result to Data Service.
        
        Strategies:
        - simple_oversample: Duplicate minority class rows
        - simple_undersample: Remove majority class rows
        - hybrid: Balance to median count
        - smote: SMOTE synthetic oversampling
        - tabudiff: AI synthetic generation
        
        Returns dict with dataset_id, dataset_url, original_counts, new_counts
        """
        # 1. Download dataset from GCS URL
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")

        # 2. Validate target column
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found. Available: {list(df.columns)}")

        # Constraint: Target must be categorical
        if pd.api.types.is_numeric_dtype(df[target_column]) and df[target_column].nunique() > 20:
            raise ValueError(f"Target '{target_column}' appears to be continuous. Balancing is only for categorical targets.")

        # 3. Analyze counts
        counts = df[target_column].value_counts()
        original_counts = {str(k): int(v) for k, v in counts.to_dict().items()}

        if len(counts) < 2:
            raise ValueError("Target column must have at least 2 classes")

        max_class_count = int(counts.max())
        min_class_count = int(counts.min())
        logger.info(f"Balancing '{target_column}'. Max: {max_class_count}, Min: {min_class_count}. Counts: {original_counts}")

        # 4. Apply balancing strategy
        if strategy == "simple_undersample":
            final_df = self._simple_undersample(df, target_column)
        elif strategy == "smote":
            final_df = self._smote_balance(df, target_column, max_class_count)
        elif strategy == "tabudiff":
            final_df = self._tabudiff_balance(df, target_column, max_class_count)
        elif strategy == "hybrid":
            final_df = self._hybrid_balance(df, target_column)
        else:  # Default: simple_oversample
            final_df = self._simple_oversample(df, target_column, max_class_count)

        # 5. Shuffle result
        final_df = final_df.sample(frac=1, random_state=42).reset_index(drop=True)
        new_counts = {str(k): int(v) for k, v in final_df[target_column].value_counts().to_dict().items()}
        
        logger.info(f"Balanced: {len(df)} -> {len(final_df)} rows. New counts: {new_counts}")

        # 6. Upload to Data Service
        return self._upload_result(final_df, user_id, strategy, target_column, original_counts, new_counts)

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        strategy: str,
        target_column: str,
        original_counts: Dict,
        new_counts: Dict
    ) -> Dict[str, Any]:
        """Upload balanced dataset to Data Service"""
        try:
            csv_data = df.to_csv(index=False)
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"balanced_{strategy}_{target_column}.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded balanced dataset: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "original_counts": original_counts,
                "new_counts": new_counts,
                "strategy": strategy,
                "message": f"Balanced using {strategy}. Rows: {result.get('row_count', len(df))}"
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload balanced dataset: {e}")
            raise ValueError(f"Failed to upload balanced dataset: {e}")

    def _simple_oversample(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """Simple random oversampling - duplicate minority class rows"""
        counts = df[target].value_counts()
        dfs = []
        
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            dfs.append(cls_df)
            
            if count < max_count and count > 0:
                n_needed = max_count - count
                oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                dfs.append(oversampled)
        
        return pd.concat(dfs, ignore_index=True)

    def _simple_undersample(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Simple random undersampling - remove majority class rows"""
        counts = df[target].value_counts()
        min_count = int(counts.min())
        
        if min_count == 0:
            # Can't undersample to 0, use next smallest non-zero
            non_zero_counts = counts[counts > 0]
            if len(non_zero_counts) == 0:
                raise ValueError("All classes have 0 samples")
            min_count = int(non_zero_counts.min())
        
        dfs = []
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            
            if count > min_count:
                dfs.append(cls_df.sample(min_count, random_state=42))
            elif count > 0:
                dfs.append(cls_df)
        
        return pd.concat(dfs, ignore_index=True)

    def _hybrid_balance(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Undersample majority + oversample minority to median count"""
        counts = df[target].value_counts()
        target_count = int(counts.median())  # Use median, not average
        
        if target_count == 0:
            target_count = max(1, int(counts.max() / 2))
        
        logger.info(f"Hybrid: targeting {target_count} samples per class")

        dfs = []
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            
            if count == 0:
                continue
            elif count > target_count:
                dfs.append(cls_df.sample(target_count, random_state=42))
            elif count < target_count:
                dfs.append(cls_df)
                n_needed = target_count - count
                dfs.append(cls_df.sample(n_needed, replace=True, random_state=42))
            else:
                dfs.append(cls_df)
        
        return pd.concat(dfs, ignore_index=True)

    def _smote_balance(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """SMOTE synthetic oversampling for numeric features"""
        try:
            from imblearn.over_sampling import SMOTE
            
            X = df.drop(columns=[target])
            y = df[target]
            
            # SMOTE only works with numeric data
            numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
            
            if not numeric_cols:
                logger.warning("No numeric columns for SMOTE, using simple oversample")
                return self._simple_oversample(df, target, max_count)
            
            # One-hot encode categorical columns for SMOTE
            X_encoded = pd.get_dummies(X, drop_first=True)
            
            # Check min samples per class (SMOTE needs at least k_neighbors+1)
            min_samples = y.value_counts().min()
            k_neighbors = min(5, max(1, min_samples - 1))
            
            if min_samples < 2:
                logger.warning("Too few samples for SMOTE, using simple oversample")
                return self._simple_oversample(df, target, max_count)
            
            smote = SMOTE(sampling_strategy='auto', k_neighbors=k_neighbors, random_state=42)
            X_res, y_res = smote.fit_resample(X_encoded, y)
            
            # Reconstruct dataframe
            result_df = pd.DataFrame(X_res, columns=X_encoded.columns)
            result_df[target] = y_res
            
            return result_df

        except ImportError:
            logger.warning("imblearn not installed, using simple oversample")
            return self._simple_oversample(df, target, max_count)
        except Exception as e:
            logger.warning(f"SMOTE failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)

    def _tabudiff_balance(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """Generate synthetic data for minority classes using TabuDiff"""
        try:
            import genuity
            from genuity.core_generator import TabuDiffBasicAPI

            counts = df[target].value_counts()
            balanced_dfs = [df.copy()]  # Keep original

            for cls in counts.index:
                count = counts[cls]
                n_needed = max_count - count
                
                if n_needed <= 0:
                    continue

                cls_df = df[df[target] == cls]
                
                if len(cls_df) < 5:
                    # Too few samples for training, use simple oversample
                    logger.warning(f"Class '{cls}' has only {len(cls_df)} samples, using oversample")
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    balanced_dfs.append(oversampled)
                    continue

                logger.info(f"Generating {n_needed} synthetic rows for class '{cls}' using TabuDiff")

                try:
                    # Drop target for generation, we know what class these belong to
                    cls_features = cls_df.drop(columns=[target])
                    
                    preprocessor = genuity.TabularPreprocessor(verbose=False)
                    proc_res = preprocessor.fit_transform(cls_features)
                    proc_df = proc_res.get('preprocessed', cls_features)

                    model = TabuDiffBasicAPI()
                    model.fit_dataframe(proc_df, verbose=False)
                    synthetic_raw = model.generate_dataframe(num_samples=n_needed)

                    postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
                    synthetic_features = postprocessor.inverse_transform_modified_data(synthetic_raw)
                    
                    # Add target column back
                    synthetic_features[target] = cls
                    balanced_dfs.append(synthetic_features)

                except Exception as e:
                    logger.warning(f"TabuDiff failed for class {cls}: {e}, using simple oversample")
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    balanced_dfs.append(oversampled)

            return pd.concat(balanced_dfs, ignore_index=True)

        except ImportError as e:
            logger.warning(f"TabuDiff import failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)
        except Exception as e:
            logger.warning(f"TabuDiff failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)
