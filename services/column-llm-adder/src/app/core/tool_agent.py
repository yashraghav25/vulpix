"""Tool Agent for Column LLM Adder - Text columns only"""
import os
import io
import logging
import requests
import pandas as pd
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


class ColumnLLMToolAgent:
    """Intelligent agent for Column LLM Adder - infers column name and context columns"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. new_column_name - what to name the new column
        2. context_columns - which columns to use as context for generation
        
        Note: We only generate TEXT columns now.
        """
        user_specification = user_specification or ""
        try:
            # Download sample for analysis
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = load_dataframe_from_content(response.content, dataset_url, nrows=50)
            
            # Try LLM-based decision first
            if self.llm and user_specification:
                llm_result = self._llm_analyze(user_specification, df)
                if llm_result:
                    return llm_result
            
            # Fall back to heuristics
            return self._heuristic_analyze(user_specification, df)
            
        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using defaults")
            return {"new_column_name": None, "context_columns": []}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide column name and context"""
        try:
            columns_info = ", ".join(df.columns[:15])
            
            prompt = f"""Analyze this request to add a new TEXT column to a dataset.

Request: "{user_specification}"
Existing columns: {columns_info}

Determine:
1. new_column_name: A good name for the new column (snake_case, lowercase, max 30 chars)
2. context_columns: Which existing columns should be used as context (list up to 5)

Return ONLY a JSON object (no markdown):
{{"new_column_name": "column_name", "context_columns": ["col1", "col2"]}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            import json
            import re
            
            # Extract JSON object using regex (searches for longest { ... } block)
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                json_str = match.group(0)
                result = json.loads(json_str)
            else:
                 # Fallback: try raw content
                 result = json.loads(content)
            
            # Validate context columns exist
            valid_context = [c for c in result.get("context_columns", []) if c in df.columns]
            result["context_columns"] = valid_context
            
            logger.info(f"LLM decision: {result}")
            return result
            
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
            return None

    def _heuristic_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Heuristic-based parameter selection"""
        spec_lower = user_specification.lower()
        
        # Extract potential column name
        words = spec_lower.split()
        name_words = [w for w in words if w not in ["add", "create", "new", "column", "the", "a", "an", "for", "generate"]][:3]
        new_column_name = "_".join(name_words) if name_words else "new_column"
        new_column_name = new_column_name[:30]
        
        # Use first 5 columns as context
        context_columns = df.columns[:5].tolist()
        
        return {
            "new_column_name": new_column_name,
            "context_columns": context_columns
        }
