"""Tool Agent for Imputer Service - LLM-enhanced with heuristic fallback"""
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
            logger.warning("langchain_openai not installed, falling back to heuristics")
            return None
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            logger.warning("langchain_google_genai not installed, falling back to heuristics")
            return None
    
    return None


class ImputerToolAgent:
    """Intelligent agent for Imputer Service - infers imputation strategy"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine imputation strategy.
        """
        user_specification = user_specification or ""
        
        try:
            # Download sample for analysis
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = load_dataframe_from_content(response.content, dataset_url, nrows=1000)
            
            # Try LLM-based decision first
            if self.llm and user_specification:
                llm_result = self._llm_analyze(user_specification, df)
                if llm_result:
                    return llm_result
            
            # Fall back to heuristics
            return self._heuristic_analyze(user_specification, df)
            
        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using default strategy")
            return {"strategy": "auto"}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide imputation strategy"""
        try:
            # Build missing value context
            missing_info = []
            for col in df.columns:
                missing_count = df[col].isna().sum()
                if missing_count > 0:
                    dtype = "numeric" if pd.api.types.is_numeric_dtype(df[col]) else "categorical"
                    missing_pct = missing_count / len(df) * 100
                    missing_info.append(f"- {col}: {dtype}, {missing_count} missing ({missing_pct:.1f}%)")
            
            if not missing_info:
                return {"strategy": "auto"}
            
            prompt = f"""You are Vulpix, an expert data imputation specialist. Decide the best imputation strategy.

## User Request
"{user_specification}"

## Dataset Info
- Rows: {len(df)}
- Columns: {len(df.columns)}

## Columns with Missing Values
{chr(10).join(missing_info) if missing_info else "No missing values found"}

## Available Strategies
- mean: Replace missing numeric values with column mean. Fast, simple. Risk: sensitive to outliers.
- median: Replace missing numeric with column median. Better for skewed data and datasets with outliers.
- mode: Replace missing with most frequent value. Best for categorical columns.
- ml: Use machine learning (iterative imputation with predictive models). Highest quality — preserves inter-column relationships. Slower.
- auto: Let system decide per-column based on data type (numeric→median, categorical→mode).

## Decision Tree (FOLLOW THIS STRICTLY)

**Step 1: Does the user explicitly name a strategy?**
- YES → Use that exact strategy. Done.
- NO → Go to Step 2.

**Step 2: What does the user emphasize?**
- "best", "accurate", "quality", "precise" → `ml`
- "fast", "quick", "simple" → `mean` (if numeric-heavy) or `mode` (if categorical-heavy)
- Nothing specific → Go to Step 3.

**Step 3: Analyze the missing data profile:**
- If >70% of missing columns are categorical → `mode`
- If >70% of missing columns are numeric AND data is skewed (large std) → `median`
- If >70% of missing columns are numeric AND data is roughly normal → `mean`
- If mixed types with complex inter-column dependencies → `auto`
- If dataset has <500 rows AND many missing cells → `ml` (small enough to be fast, quality matters)
- Default fallback → `auto`

## Output
Respond with ONLY a JSON object (no markdown):
{{"strategy": "strategy_name"}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            # Parse JSON
            import json
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            result = json.loads(content)
            result.setdefault("strategy", "auto")
            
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
        """Heuristic-based strategy selection"""
        spec_lower = user_specification.lower()
        
        # Check for explicit preferences
        if "ml" in spec_lower or "machine learning" in spec_lower or "best" in spec_lower or "accurate" in spec_lower:
            return {"strategy": "ml"}
        elif "median" in spec_lower:
            return {"strategy": "median"}
        elif "mean" in spec_lower or "average" in spec_lower:
            return {"strategy": "mean"}
        elif "mode" in spec_lower or "frequent" in spec_lower:
            return {"strategy": "mode"}
        elif "fast" in spec_lower or "quick" in spec_lower:
            return {"strategy": "mean"}
        
        # Auto-decide based on data
        numeric_missing = 0
        categorical_missing = 0
        
        for col in df.columns:
            if df[col].isna().any():
                if pd.api.types.is_numeric_dtype(df[col]):
                    numeric_missing += df[col].isna().sum()
                else:
                    categorical_missing += df[col].isna().sum()
        
        if categorical_missing > numeric_missing:
            return {"strategy": "mode"}
        elif numeric_missing > 0:
            return {"strategy": "median"}
        else:
            return {"strategy": "auto"}
