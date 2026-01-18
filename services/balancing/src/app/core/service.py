"""Core business logic for Balancing Service - GCS URL Pattern"""
import os
import logging
import requests
import pandas as pd
from typing import Dict, Any

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class BalancingService:
    """Service for class balancing - uses GCS URLs"""

    def balance_dataset(
        self,
        dataset_url: str,
        user_id: str,
        target_column: str,
        strategy: str = "simple_oversample"
    ) -> Dict[str, Any]:
        """
        Balance dataset by downloading from URL and uploading result to Data Service.
        
        Returns dict with dataset_id, dataset_url, original_counts, new_counts
        """
        # 1. Download dataset from GCS URL
        try:
            logger.info(f"Downloading dataset from URL")
            df = pd.read_csv(dataset_url)
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

        # 2. Validate target column
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found. Available: {list(df.columns)}")

        # Constraint: Target must be categorical
        if pd.api.types.is_numeric_dtype(df[target_column]) and df[target_column].nunique() > 20:
            raise ValueError(f"Target '{target_column}' appears to be continuous. Balancing is only for categorical targets.")

        # 3. Analyze counts
        counts = df[target_column].value_counts()
        original_counts = counts.to_dict()

        if len(counts) < 2:
            raise ValueError("Target column must have at least 2 classes")

        max_class_count = counts.max()
        logger.info(f"Balancing '{target_column}'. Max: {max_class_count}. Original: {original_counts}")

        # 4. Apply balancing strategy
        if strategy == "simple_undersample":
            final_df = self._simple_undersample(df, target_column)
        elif strategy == "smote":
            final_df = self._smote_balance(df, target_column, max_class_count)
        elif strategy == "tabudiff":
            final_df = self._tabudiff_balance(df, target_column, max_class_count)
        elif strategy == "hybrid":
            final_df = self._hybrid_balance(df, target_column)
        else:
            final_df = self._simple_oversample(df, target_column, max_class_count)

        # 5. Shuffle result
        final_df = final_df.sample(frac=1, random_state=42).reset_index(drop=True)
        new_counts = final_df[target_column].value_counts().to_dict()

        # 6. Upload to Data Service with filename for tracking
        try:
            csv_data = final_df.to_csv(index=False)
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"balanced_{strategy}_{target_column}.csv"  # FIX #3: Added filename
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
                "row_count": result.get("row_count"),
                "column_count": result.get("column_count")
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload balanced dataset: {e}")
            raise ValueError(f"Failed to upload balanced dataset: {e}")

    def _simple_oversample(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """Simple random oversampling"""
        counts = df[target].value_counts()
        dfs = []
        for cls, count in counts.items():
            cls_df = df[df[target] == cls]
            dfs.append(cls_df)
            if count < max_count:
                n_needed = max_count - count
                oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                dfs.append(oversampled)
        return pd.concat(dfs, ignore_index=True)

    def _simple_undersample(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Simple random undersampling"""
        counts = df[target].value_counts()
        min_count = counts.min()
        dfs = []
        for cls, count in counts.items():
            cls_df = df[df[target] == cls]
            if count > min_count:
                dfs.append(cls_df.sample(min_count, random_state=42))
            else:
                dfs.append(cls_df)
        return pd.concat(dfs, ignore_index=True)

    def _hybrid_balance(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Undersample majority + oversample minority to middle"""
        counts = df[target].value_counts()
        target_count = int((counts.min() + counts.max()) / 2)
        logger.info(f"Hybrid: targeting {target_count} samples per class")

        dfs = []
        for cls, count in counts.items():
            cls_df = df[df[target] == cls]
            if count > target_count:
                dfs.append(cls_df.sample(target_count, random_state=42))
            elif count < target_count:
                dfs.append(cls_df)
                n_needed = target_count - count
                dfs.append(cls_df.sample(n_needed, replace=True, random_state=42))
            else:
                dfs.append(cls_df)
        return pd.concat(dfs, ignore_index=True)

    def _smote_balance(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """SMOTE with Genuity preprocessing"""
        try:
            from imblearn.over_sampling import SMOTE
            import genuity

            preprocessor = genuity.TabularPreprocessor(verbose=False)
            X = df.drop(columns=[target])
            y = df[target]

            proc_result = preprocessor.fit_transform(X)
            processed_X = proc_result['preprocessed']

            smote = SMOTE(sampling_strategy='auto', random_state=42)
            X_res, y_res = smote.fit_resample(processed_X, y)

            postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
            decoded_X = postprocessor.inverse_transform_modified_data(X_res)

            return pd.concat([decoded_X.reset_index(drop=True), y_res.reset_index(drop=True)], axis=1)

        except Exception as e:
            logger.warning(f"SMOTE failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)

    def _tabudiff_balance(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """TabuDiff synthetic generation for minority classes"""
        try:
            import genuity
            from genuity.core_generator import TabuDiffBasicAPI

            counts = df[target].value_counts()
            balanced_dfs = [df]  # Keep original

            for cls, count in counts.items():
                n_needed = max_count - count
                if n_needed <= 0:
                    continue

                cls_df = df[df[target] == cls]
                logger.info(f"Generating {n_needed} rows for class '{cls}' using TabuDiff")

                try:
                    preprocessor = genuity.TabularPreprocessor(verbose=False)
                    proc_res = preprocessor.fit_transform(cls_df)
                    proc_df = proc_res['preprocessed']

                    model = TabuDiffBasicAPI()
                    model.fit_dataframe(proc_df, verbose=False)
                    synthetic_raw = model.generate_dataframe(num_samples=n_needed)

                    postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
                    synthetic_data = postprocessor.inverse_transform_modified_data(synthetic_raw)
                    balanced_dfs.append(synthetic_data)

                except Exception as e:
                    logger.warning(f"TabuDiff failed for class {cls}: {e}, using simple oversample")
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    balanced_dfs.append(oversampled)

            return pd.concat(balanced_dfs, ignore_index=True)

        except Exception as e:
            logger.warning(f"TabuDiff import failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)
