"""Core business logic for Composer Service"""
import sys
import uuid
import pandas as pd
from pathlib import Path
from typing import List

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

from ..models.schemas import ComposeRequest

class ComposerService:
    """Service for composing datasets (Join/Concat)"""
    
    def __init__(self):
        self.storage = get_storage()
        
    def _load(self, dataset_id: str) -> pd.DataFrame:
        """Helper to load dataframe"""
        try:
            return self.storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")
        except Exception:
            raise ValueError(f"Dataset {dataset_id} not found")

    def compose(self, request: ComposeRequest) -> str:
        """Execute composition logic"""
        result_df = None
        
        if request.operation_type == "join":
            config = request.join_config
            if not config:
                raise ValueError("join_config is required for 'join' operation")
            
            left_df = self._load(config.left_dataset_id)
            right_df = self._load(config.right_dataset_id)
            
            result_df = pd.merge(
                left_df,
                right_df,
                how=config.how,
                on=config.on,
                left_on=config.left_on,
                right_on=config.right_on
            )
            
        elif request.operation_type == "concat":
            config = request.concat_config
            if not config:
                raise ValueError("concat_config is required for 'concat' operation")
            
            dfs = [self._load(did) for did in config.dataset_ids]
            if not dfs:
                raise ValueError("No datasets provided for concatenation")
                
            result_df = pd.concat(dfs, axis=config.axis, ignore_index=config.ignore_index)
            
        else:
            raise ValueError(f"Unknown operation type: {request.operation_type}")
            
        # Save result
        new_dataset_id = str(uuid.uuid4())
        self.storage.save_dataframe(result_df, f"datasets/{new_dataset_id}/data.parquet")
        
        return new_dataset_id
