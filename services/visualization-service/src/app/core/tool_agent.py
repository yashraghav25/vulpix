"""Tool Agent for Visualization Service - LLM-enhanced with heuristic fallback"""
import os
import io
import logging
import pandas as pd
import requests
from typing import Dict, Any, Optional, List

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
            return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            logger.warning("langchain_google_genai not installed, falling back to heuristics")
            return None
    
    return None


class VisualizationToolAgent:
    """Intelligent agent for Visualization Service - infers chart type and columns"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. chart_type - which visualization to create
        2. columns - which columns to include
        """
        try:
            # Download sample for analysis
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = pd.read_csv(io.StringIO(response.text), nrows=500)
            
            # Try LLM-based decision first
            if self.llm and user_specification:
                llm_result = self._llm_analyze(user_specification, df)
                if llm_result:
                    return llm_result
            
            # Fall back to heuristics
            return self._heuristic_analyze(user_specification or "", df)
            
        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using auto")
            return {"chart_type": "auto", "columns": []}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide chart type and columns"""
        try:
            # Build column context
            columns_info = []
            for col in df.columns:
                dtype = "numeric" if pd.api.types.is_numeric_dtype(df[col]) else "categorical"
                nunique = df[col].nunique()
                columns_info.append(f"- {col}: {dtype}, {nunique} unique values")
            
            prompt = f"""You are a data visualization expert. Decide the best chart type.

## User Request
"{user_specification}"

## Dataset Columns
{chr(10).join(columns_info)}

## Available Chart Types
- histogram: Distribution of a single numeric column
- scatter: Relationship between two numeric columns
- bar: Comparison of categorical values or counts
- correlation: Heatmap of correlations between all numeric columns
- boxplot: Distribution and outliers
- kde: Kernel density estimation
- auto: Let system decide

## Rules
1. If user asks for "distribution" or "histogram" → histogram
2. If user asks for "relationship" or "vs" → scatter
3. If user mentions two numeric columns → scatter
4. If user asks for "correlation" or "heatmap" → correlation
5. If user mentions a categorical column → bar
6. Extract column names that user refers to

## Output
Respond with ONLY a JSON object (no markdown):
{{"chart_type": "histogram", "columns": ["column_name"]}}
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
            result.setdefault("chart_type", "auto")
            result.setdefault("columns", [])
            
            # Validate columns exist
            valid_columns = [c for c in result.get("columns", []) if c in df.columns]
            result["columns"] = valid_columns
            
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
        """Heuristic-based chart type and column selection"""
        spec_lower = user_specification.lower()
        
        # Determine chart type from keywords
        chart_type = "auto"
        if "histogram" in spec_lower or "distribution" in spec_lower:
            chart_type = "histogram"
        elif "scatter" in spec_lower or " vs " in spec_lower or "relationship" in spec_lower:
            chart_type = "scatter"
        elif "correlation" in spec_lower or "heatmap" in spec_lower:
            chart_type = "correlation"
        elif "bar" in spec_lower or "count" in spec_lower:
            chart_type = "bar"
        elif "box" in spec_lower or "outlier" in spec_lower:
            chart_type = "boxplot"
        
        # Try to extract column names
        columns = []
        for col in df.columns:
            if col.lower() in spec_lower:
                columns.append(col)
        
        return {
            "chart_type": chart_type,
            "columns": columns
        }
