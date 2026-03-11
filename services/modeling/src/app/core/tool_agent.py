"""Tool Agent for Modeling Service - LLM-enhanced with heuristic fallback"""
import os
import io
import logging
import pandas as pd
import requests
from typing import Dict, Any, List, Optional
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)


def get_llm():
    """Get LLM instance - supports OpenAI and Gemini"""
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.1)
        except ImportError:
            return None
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            return None
    
    return None


class ModelingToolAgent:
    """Intelligent agent for Modeling - infers target_column, task_type, model_type"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. target_column - which column to predict
        2. task_type - classification or regression
        3. model_type - xgboost, random_forest, etc.
        """
        user_specification = user_specification or ""
        try:
            # Download sample for analysis
            dataset_url = dataset_url.strip().rstrip('.')
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = load_dataframe_from_content(response.content, dataset_url, nrows=500)
            
            # Try LLM-based decision first
            if self.llm and user_specification:
                llm_result = self._llm_analyze(user_specification, df)
                if llm_result:
                    return llm_result
            
            # Fall back to heuristics
            return self._heuristic_analyze(user_specification, df)
            
        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using defaults")
            # Still try to download and pick last column as target
            try:
                response = requests.get(dataset_url, timeout=60)
                response.raise_for_status()
                df = load_dataframe_from_content(response.content, dataset_url, nrows=100)
                return self._heuristic_analyze(user_specification or "", df)
            except Exception:
                # Absolute last resort - return classification with unknown target
                return {"target_column": None, "task_type": "classification", "model_type": "xgboost"}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide modeling parameters"""
        try:
            # Build column info
            columns_info = []
            for col in df.columns:
                dtype = "numeric" if pd.api.types.is_numeric_dtype(df[col]) else "categorical"
                nunique = df[col].nunique()
                columns_info.append(f"- {col}: {dtype}, {nunique} unique values")
            
            prompt = f"""Decide ML modeling parameters based on user request and dataset.

## User Request
"{user_specification}"

## Dataset Columns
{chr(10).join(columns_info)}

## Options
target_column: Which column to predict (must be from the list above)
task_type: "classification" (if target is categorical/binary) or "regression" (if target is numeric/continuous)
model_type: "xgboost" (best accuracy), "random_forest" (interpretable), "lightgbm" (fast)

## Rules
1. If user mentions a column name, that's likely the target
2. If target has few unique values (2-10), it's classification
3. If target has many unique numeric values, it's regression
4. Default to xgboost unless user mentions speed (lightgbm) or interpretability (random_forest)

## Output
Respond with ONLY a JSON object (no markdown):
{{"target_column": "column_name", "task_type": "classification", "model_type": "xgboost"}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            import json
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            result = json.loads(content)
            
            # Validate target column exists
            if result.get("target_column") and result["target_column"] not in df.columns:
                result["target_column"] = None  # Will be fixed by _validate_llm_target
            
            result.setdefault("task_type", "classification")
            result.setdefault("model_type", "xgboost")
            
            logger.info(f"LLM decision: {result}")
            # Validate that LLM gave a real column; fall back to heuristics if not
            result = self._validate_llm_target(result, df, user_specification)
            return result
            
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
            return None

    def _validate_llm_target(self, result: dict, df: pd.DataFrame, user_specification: str) -> dict:
        """If LLM returned bad target, fall back to heuristics"""
        if not result.get("target_column") or result["target_column"] not in df.columns:
            # LLM hallucinated column or returned None -> use heuristic
            heuristic = self._heuristic_analyze(user_specification, df)
            result["target_column"] = heuristic["target_column"]
        return result

    def _heuristic_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Heuristic-based parameter selection"""
        spec_lower = user_specification.lower()
        
        # Try to find target column from specification
        target_column = None
        for col in df.columns:
            if col.lower() in spec_lower:
                target_column = col
                break
        
        # If not found, guess last column or one with "target"/"label" in name
        if not target_column:
            for col in df.columns:
                if any(kw in col.lower() for kw in ["target", "label", "class", "outcome"]):
                    target_column = col
                    break
        
        if not target_column:
            target_column = df.columns[-1]  # Last column as default
        
        # Determine task type
        task_type = "classification"
        if target_column:
            target_nunique = df[target_column].nunique()
            if pd.api.types.is_numeric_dtype(df[target_column]) and target_nunique > 10:
                task_type = "regression"
        
        if "regress" in spec_lower or "predict value" in spec_lower or "continuous" in spec_lower:
            task_type = "regression"
        elif "classif" in spec_lower or "categorize" in spec_lower:
            task_type = "classification"
        
        # Determine model type
        model_type = "xgboost"
        if "fast" in spec_lower or "quick" in spec_lower:
            model_type = "lightgbm"
        elif "interpret" in spec_lower or "explain" in spec_lower:
            model_type = "random_forest"
        
        return {
            "target_column": target_column,
            "task_type": task_type,
            "model_type": model_type
        }
