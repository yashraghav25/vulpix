"""Core business logic for Balancing Service"""
import sys
import uuid
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple

logger = logging.getLogger(__name__)

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

from ..models.schemas import BalanceRequest

class BalancingService:
    """Service for class balancing"""
    
    def __init__(self):
        self.storage = get_storage()
        
    def balance_dataset(self, request: BalanceRequest) -> Tuple[str, dict, dict]:
        """Balance dataset by oversampling to match the majority class"""
        try:
            df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.csv")
        except Exception:
            raise ValueError(f"Dataset {request.dataset_id} not found")
        
        target = request.target_column
        if target not in df.columns:
            raise ValueError(f"Target column '{target}' not found")
            
        # Constraint: Target must be categorical
        if pd.api.types.is_numeric_dtype(df[target]) and df[target].nunique() > 20:
             raise ValueError(f"Target '{target}' appears to be continuous (numeric with >20 unique values). Balancing is only supported for categorical targets.")
            
        # Analyze counts
        counts = df[target].value_counts()
        original_counts = counts.to_dict()
        
        if len(counts) < 2:
            raise ValueError("Target column must have at least 2 classes")
            
        # Target Goal: Match the count of the majority class
        max_class_count = counts.max()
        logger.info(f"Balancing target '{target}'. Max class count: {max_class_count}. Original counts: {original_counts}")
        
        final_df = None

        if request.strategy == "simple_undersample":
             # Downsample all to minority count
             min_class_count = counts.min()
             dfs = []
             for cls, count in counts.items():
                cls_df = df[df[target] == cls]
                if count > min_class_count:
                    dfs.append(cls_df.sample(min_class_count, random_state=42))
                else:
                    dfs.append(cls_df)
             final_df = pd.concat(dfs)
             
        elif request.strategy == "smote":
            # SMOTE: Synthetic Minority Over-sampling Technique
            from imblearn.over_sampling import SMOTE
            import genuity
            
            # Use Genuity Preprocessor for robust encoding (v1.0.0 API)
            # TabularPreprocessor uses default one-hot encoding for categoricals
            preprocessor = genuity.TabularPreprocessor(verbose=False)
            
            # Separate features and target
            X = df.drop(columns=[target])
            y = df[target]
            
            # Fit transform X
            try:
                processed_X_dict = preprocessor.fit_transform(X)
                processed_X = processed_X_dict['preprocessed']
            except Exception as e:
                logger.error(f"Preprocessing failed: {e}")
                raise ValueError(f"Genuity Preprocessing failed: {e}")
            
            # Apply SMOTE
            try:
                smote = SMOTE(sampling_strategy='auto', random_state=42)
                X_res, y_res = smote.fit_resample(processed_X, y)
            except Exception as e:
                 # Fallback for very small classes or compatible issues
                 logger.warning(f"SMOTE failed ({e}), falling back to simple oversampling")
                 return self._simple_oversample(df, target, max_class_count)

            # Inverse Transform X
            # We need to use TabularPostprocessor
            postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
            decoded_X = postprocessor.inverse_transform_modified_data(X_res)
            
            # Recombine
            final_df = pd.concat([decoded_X, y_res], axis=1)
            
        elif request.strategy == "tabudiff":
            # Genuity TabuDiff Generation for minority classes
            import genuity
            from genuity.core_generator import TabuDiffBasicAPI
            
            balanced_dfs = []
            majority_class = counts.idxmax()
            
            for cls, count in counts.items():
                cls_df = df[df[target] == cls]
                n_needed = max_class_count - count
                
                balanced_dfs.append(cls_df) # Keep original
                
                if n_needed > 0:
                    logger.info(f"Generating {n_needed} rows for class '{cls}' using TabuDiff")
                    
                    # Preprocess data to ensure all numeric for TabuDiff
                    preprocessor = genuity.TabularPreprocessor(verbose=False)
                    try:
                        proc_res = preprocessor.fit_transform(cls_df)
                        proc_df = proc_res['preprocessed']
                    except Exception as e:
                        logger.error(f"Preprocessing failed for class {cls}: {e}")
                        # Fallback to simple oversample if preprocessing fails (e.g. text columns)
                        oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                        balanced_dfs.append(oversampled) 
                        continue

                    # Initialize TabuDiff (v1.0.0 API - no config in constructor)
                    model = TabuDiffBasicAPI()
                    
                    # Fit on preprocessed dataframe
                    try:
                        model.fit_dataframe(proc_df, verbose=False)
                    except Exception as e:
                        logger.error(f"TabuDiff training failed for class {cls}: {e}")
                        oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                        balanced_dfs.append(oversampled)
                        continue
                    
                    # Generate
                    try:
                        synthetic_raw_df = model.generate_dataframe(num_samples=n_needed)
                    except Exception as e:
                        logger.error(f"TabuDiff generation failed for class {cls}: {e}")
                        oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                        balanced_dfs.append(oversampled)
                        continue
                    
                    # Inverse Transform
                    postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
                    try:
                        synthetic_data = postprocessor.inverse_transform_modified_data(synthetic_raw_df)
                    except Exception as e:
                         # Fallback if inverse transform fails
                         logger.error(f"Postprocessing failed: {e}")
                         synthetic_data = synthetic_raw_df # Return raw? No, better to sample original
                         synthetic_data = cls_df.sample(n_needed, replace=True, random_state=42)

                    balanced_dfs.append(synthetic_data)
                    
            final_df = pd.concat(balanced_dfs)
            
        elif request.strategy == "hybrid":
            # Hybrid: Undersample majority + oversample minority to meet in middle
            min_class_count = counts.min()
            max_class_count = counts.max()
            target_count = int((min_class_count + max_class_count) / 2)
            
            logger.info(f"Hybrid balancing: targeting {target_count} samples per class")
            
            dfs = []
            for cls, count in counts.items():
                cls_df = df[df[target] == cls]
                
                if count > target_count:
                    # Undersample
                    dfs.append(cls_df.sample(target_count, random_state=42))
                elif count < target_count:
                    # Oversample
                    n_needed = target_count - count
                    dfs.append(cls_df)
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    dfs.append(oversampled)
                else:
                    dfs.append(cls_df)
            
            final_df = pd.concat(dfs)
            
        else:
             # Default: Simple Oversample
             final_df = self._simple_oversample(df, target, max_class_count)

        # Shuffle Final Result
        if final_df is not None:
             final_df = final_df.sample(frac=1, random_state=42).reset_index(drop=True)
             
             # Validation checks
             new_counts = final_df[target].value_counts().to_dict()
             
             # Save
             new_id = str(uuid.uuid4())
             self.storage.save_dataframe(final_df, f"datasets/{new_id}/data.csv")
             
             return new_id, original_counts, new_counts
        else:
             raise ValueError("Balancing failed to produce a result dataframe.")

    def _simple_oversample(self, df, target, max_class_count):
        """Helper for simple oversampling"""
        counts = df[target].value_counts()
        dfs = []
        for cls, count in counts.items():
            cls_df = df[df[target] == cls]
            n_needed = max_class_count - count
            
            dfs.append(cls_df)
            if n_needed > 0:
                oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                dfs.append(oversampled)
        return pd.concat(dfs)


