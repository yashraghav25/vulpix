"""Tool Agent for Outlier Detector - LLM-enhanced with heuristic fallback"""
import os
import io
import logging
import pandas as pd
import numpy as np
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


class OutlierDetectorToolAgent:
    """Intelligent agent for Outlier Detector - infers method, threshold, action"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. method - iqr, zscore, or isolation_forest
        2. threshold - sensitivity level
        3. action - flag, remove, or cap
        """
        user_specification = user_specification or ""
        try:
            # Download sample for analysis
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
            return {"method": "iqr", "threshold": 1.5, "action": "flag"}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide outlier detection parameters"""
        try:
            # Build column stats for context
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            stats_info = []
            for col in numeric_cols[:10]:
                stats_info.append(f"- {col}: min={df[col].min():.2f}, max={df[col].max():.2f}, mean={df[col].mean():.2f}, std={df[col].std():.2f}")
            
            prompt = f"""You are Vulpix, an expert data quality specialist. Decide outlier detection parameters based on user request and data.

## User Request
"{user_specification}"

## Dataset Info
- Rows: {len(df)}
- Numeric columns: {len(numeric_cols)}

## Column Statistics
{chr(10).join(stats_info) if stats_info else "No numeric columns"}

## Parameters to Decide

### method
Decision Tree:
1. User explicitly mentions "zscore" / "z-score" → `zscore`
2. User explicitly mentions "isolation forest" / "forest" → `isolation_forest`
3. User explicitly mentions "iqr" → `iqr`
4. Data has high skewness (look at min/max spread vs mean) → `iqr` (robust to skew)
5. Data looks roughly normal (mean ≈ median, symmetric spread) → `zscore`
6. Many numeric columns (>5) with complex interactions → `isolation_forest`
7. Default → `iqr`

### threshold
- For IQR: 1.5 (standard), 1.0 (strict/aggressive), 2.5–3.0 (lenient/relaxed)
- For Z-score: 3.0 (standard), 2.0 (strict), 4.0 (lenient)
- For isolation_forest: ignored (uses contamination parameter internally)
- If user says "strict" / "aggressive" → lower threshold
- If user says "lenient" / "relaxed" → higher threshold

### action
Decision Tree:
1. User says "remove" / "delete" / "drop" → `remove` (CAUTION: destructive)
2. User says "cap" / "clip" / "winsorize" → `cap` (replaces extremes with boundary values)
3. User says "flag" / "mark" / "identify" → `flag` (non-destructive, adds column)
4. Default → `flag` (safest, non-destructive — always prefer this unless user explicitly asks otherwise)

## Output
Respond with ONLY a JSON object (no markdown):
{{"method": "iqr", "threshold": 1.5, "action": "flag"}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            import json
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            result = json.loads(content)
            result.setdefault("method", "iqr")
            result.setdefault("threshold", 1.5)
            result.setdefault("action", "flag")
            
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
        
        # Determine method
        method = "iqr"
        if "zscore" in spec_lower or "z-score" in spec_lower or "z score" in spec_lower:
            method = "zscore"
        elif "isolation" in spec_lower or "forest" in spec_lower:
            method = "isolation_forest"
        
        # Determine threshold
        threshold = 1.5 if method == "iqr" else 3.0
        if "strict" in spec_lower or "aggressive" in spec_lower:
            threshold = 1.0 if method == "iqr" else 2.0
        elif "lenient" in spec_lower or "relaxed" in spec_lower:
            threshold = 2.5 if method == "iqr" else 4.0
        
        # Determine action
        action = "flag"
        if "remove" in spec_lower or "delete" in spec_lower or "drop" in spec_lower:
            action = "remove"
        elif "cap" in spec_lower or "clip" in spec_lower or "winsor" in spec_lower:
            action = "cap"
        
        return {
            "method": method,
            "threshold": threshold,
            "action": action
        }
