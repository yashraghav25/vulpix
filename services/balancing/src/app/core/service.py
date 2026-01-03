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
            df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.parquet")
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
            from sklearn.preprocessing import LabelEncoder
            
            # Prepare data: Handle Non-numeric features need encoding for SMOTE
            # For robustness, we'll try to encode everything temporarily
            
            # 1. Identify non-numeric columns
            X = df.drop(columns=[target])
            y = df[target]
            
            # Simple encoding for SMOTE execution
            # Note: This is a simplified application of SMOTE. 
            # Production grade would need robust encoding/decoding pipelines.
            encoded_X = X.copy()
            encoders = {}
            for col in encoded_X.columns:
                if not pd.api.types.is_numeric_dtype(encoded_X[col]):
                    le = LabelEncoder()
                    # Handle NaNs by filling with placeholder
                    encoded_X[col] = le.fit_transform(encoded_X[col].astype(str))
                    encoders[col] = le
            
            # 2. Apply SMOTE
            # Strategy: 'auto' resamples all classes but the majority class
            smote = SMOTE(sampling_strategy='auto', random_state=42)
            X_res, y_res = smote.fit_resample(encoded_X, y)
            
            # 3. Decode back
            decoded_X = X_res.copy()
            for col, le in encoders.items():
                decoded_X[col] = le.inverse_transform(decoded_X[col].astype(int))
                
            final_df = pd.concat([decoded_X, y_res], axis=1) # Recombine
            
        elif request.strategy == "ctgan":
            # Genuity CTGAN Generation for minority classes
            import genuity
            
            # Setup
            balanced_dfs = []
            
            # Majority class - keep as is
            majority_class = counts.idxmax()
            
            for cls, count in counts.items():
                cls_df = df[df[target] == cls]
                n_needed = max_class_count - count
                
                balanced_dfs.append(cls_df) # Keep original
                
                if n_needed > 0:
                    logger.info(f"Generating {n_needed} rows for class '{cls}' using CTGAN")
                    # Train a quick CTGAN on just this class's data
                    # Note: Training per class captures conditional distribution strongly
                    model = genuity.CTGAN(epochs=10, batch_size=100, verbose=False)
                    model.fit(cls_df)
                    
                    synthetic_data = model.sample(n_needed)
                    balanced_dfs.append(synthetic_data)
                    
            final_df = pd.concat(balanced_dfs)
            
        else:
            # Default: Simple Oversample
            dfs = []
            for cls, count in counts.items():
                cls_df = df[df[target] == cls]
                n_needed = max_class_count - count
                
                dfs.append(cls_df)
                if n_needed > 0:
                    # Random sample with replacement
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    dfs.append(oversampled)
            final_df = pd.concat(dfs)

        # Shuffle Final Result
        final_df = final_df.sample(frac=1, random_state=42).reset_index(drop=True)
        
        # Validation checks
        new_counts = final_df[target].value_counts().to_dict()
        
        # Save
        new_id = str(uuid.uuid4())
        self.storage.save_dataframe(final_df, f"datasets/{new_id}/data.parquet")
        
        return new_id, original_counts, new_counts
