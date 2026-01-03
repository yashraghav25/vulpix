"""Core business logic for Column LLM Adder"""
import os
import sys
import uuid
import json
import logging
import pandas as pd
import numpy as np
from typing import List, Dict, Any
from pathlib import Path

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

from ..models.schemas import AddColumnRequest

logger = logging.getLogger(__name__)

class ColumnLLMService:
    """Service to add columns using LLM"""
    
    def __init__(self):
        self.storage = get_storage()
        self.api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        # In real implementation, initialize VertexAI or GenerativeAI client here
        
    def _mock_llm_call(self, prompt: str, rows: List[Dict]) -> List[Any]:
        """
        Mock LLM call for now since we don't have api key strictly defined in prompt 
        and I don't want to break if keys are missing.
        Real implementation would use `google.generativeai`
        """
        # Simple heuristic or "simulated" AI
        return [f"Generated_{r.get('id', i)}" for i, r in enumerate(rows)]

    def _call_llm_batch(self, batch: pd.DataFrame, description: str, context_cols: List[str]) -> List[Any]:
        """
        Input: Batch of rows
        Output: List of generated values
        """
        # Prepare context
        data_context = batch[context_cols].to_dict(orient='records')
        
        # In a real app, this is where we construct the prompt
        # prompt = f"Given these rows: {data_context}, generate '{description}'. Return JSON list."
        
        # Calling mocked or real inference
        # If API key exists, we could try real call, else mock
        return self._mock_llm_call(description, data_context)

    def _generate_formula(self, description: str, columns: List[str]) -> str:
        """
        Ask LLM to generate a pandas-compatible formula.
        Example: "calc risk from age and income" -> "df['age'] * 0.5 + df['income'] / 1000"
        """
        # Mocking the LLM response for now
        # In real world: prompt = f"Write a pandas expression using cols {columns} for: {description}"
        # For MVP safety, we'll return a dummy formula if description contains basic math keywords, else valid syntax
        return "10" # Placeholder safe formula
        
    def add_column(self, request: AddColumnRequest) -> str:
        """Process: Load -> (Batch -> LLM) or (Formula -> Eval) -> Append -> Save"""
        
        # 1. Load Dataset
        try:
            df = self.storage.load_dataframe(f"datasets/{request.dataset_id}/data.parquet")
        except Exception:
            raise ValueError(f"Dataset {request.dataset_id} not found")
            
        logger.info(f"Adding column '{request.new_column_name}' type '{request.column_type}'...")

        # 2. Strategy Selection
        if request.column_type == "numeric":
            # Strategies for numeric: Formula Generation
            # We want the LLM to give us a vectorized operations string
            
            # Step A: Get Formula
            formula = self._generate_formula(request.new_column_description, df.columns.tolist())
            logger.info(f"Generated formula: {formula}")
            
            # Step B: Apply Formula
            try:
                # Security Warning: eval is dangerous. In production, maintain a strict whitelist of ops.
                # Here we assume internal use / sandboxed.
                # Make df available in local scope if formula uses 'df'
                # or use pandas eval which is slightly safer for expressions
                
                # We'll support formulas that refer to columns directly or via df['col']
                # But simple pd.eval supports col naming directly usually.
                
                new_col_values = df.eval(formula)
                
                # Handle scalar result (assign to all)
                if not isinstance(new_col_values, (pd.Series, np.ndarray, list)):
                    df[request.new_column_name] = new_col_values
                else:
                    df[request.new_column_name] = new_col_values
                    
            except Exception as e:
                logger.error(f"Formula evaluation failed: {e}")
                # Fallback to 0 or Raise?
                raise ValueError(f"Failed to evaluate generated formula: {formula}. Error: {e}")
                
        else:
            # Textual or Categorical: Row-by-row (batched) generation
            
            # Determine context columns
            context_cols = request.context_columns
            if not context_cols:
                context_cols = df.columns.tolist()
                
            new_values = []
            total_rows = len(df)
            batch_size = request.batch_size
            
            for i in range(0, total_rows, batch_size):
                batch = df.iloc[i : i + batch_size]
                generated_batch = self._call_llm_batch(batch, request.new_column_description, context_cols)
                
                if len(generated_batch) != len(batch):
                     generated_batch = generated_batch[:len(batch)] + [None]*(len(batch)-len(generated_batch))
                
                new_values.extend(generated_batch)
            
            df[request.new_column_name] = new_values

        # 3. Save new dataset
        new_dataset_id = str(uuid.uuid4())
        self.storage.save_dataframe(df, f"datasets/{new_dataset_id}/data.parquet")
        
        return new_dataset_id
