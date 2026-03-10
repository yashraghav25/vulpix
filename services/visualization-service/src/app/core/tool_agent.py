"""Tool Agent for Visualization Service - LLM-enhanced with heuristic fallback"""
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
            df = load_dataframe_from_content(response.content, dataset_url, nrows=500)
            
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
            
            prompt = f"""You are a data visualization expert. Analyze the dataset and determine ALL relevant chart types that would provide valuable insights.

## User Request
"{user_specification}"

## Dataset Columns
{chr(10).join(columns_info)}

## Available Chart Types
- histogram: Distribution of numeric columns
- boxplot: Distribution and outliers for numeric columns
- violin: Density and distribution for numeric columns
- scatter: Relationship between two numeric columns (if ≥2 numeric)
- line: Trends over time or continuous sequence (if numeric/date series)
- correlation: Heatmap of correlations (if ≥2 numeric)
- pairplot: Pairwise scatter plots for multiple numeric columns (if ≥2 numeric)
- bar: Comparison of categorical values
- pie: Categorical distribution (if categorical columns exist)
- kde: Kernel density estimation for numeric columns
- qq_plot: Quantile-Quantile plot against normal distribution
- distribution_comparison: Overlays distributions of two columns

## Your Task
Return an ARRAY of ALL chart types that would be useful for this dataset.

## Decision Logic
1. **If user explicitly asks for specific chart(s)**: Return only those
2. **If user asks for "all", "comprehensive", "every chart"**: Return ALL applicable charts based on data types
3. **If user asks general question**: Return the 2-3 most relevant charts

## Data Type Rules
- If dataset has numeric columns → Include: histogram, boxplot, kde, violin, qq_plot
- If dataset has ≥2 numeric columns → Also include: scatter, correlation, pairplot
- If dataset has categorical columns → Include: bar, pie
- If user sequence implies time → Include: line
- If user mentions specific chart type → Include it first

## Output Format
Respond with ONLY a JSON object (no markdown):
{{"chart_types": ["histogram", "boxplot", "scatter", "correlation", "bar", "violin", "line", "pairplot", "qq_plot"], "columns": []}}

**Note: Return multiple chart types in the array, not just "all"**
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
            
            # Handle both old format (chart_type) and new format (chart_types)
            if "chart_types" in result:
                # New format - array of types
                chart_types = result["chart_types"]
                # If array, use "all" mode and store the list
                if isinstance(chart_types, list) and len(chart_types) > 1:
                    result["chart_type"] = "all"
                    result["suggested_charts"] = chart_types
                elif isinstance(chart_types, list) and len(chart_types) == 1:
                    result["chart_type"] = chart_types[0]
                else:
                    result["chart_type"] = "auto"
            else:
                # Old format - single type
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
        
        # Check for "all charts" request FIRST (highest priority)
        if any(keyword in spec_lower for keyword in [
            "all charts", "all graph", "all plot", "all visual",
            "every chart", "every graph", "every plot",
            "multiple chart", "multiple graph", "multiple plot",
            "comprehensive", "full analysis", "complete analysis",
            "generate all", "create all", "show all"
        ]):
            chart_type = "all"
        elif "histogram" in spec_lower or "distribution" in spec_lower:
            chart_type = "histogram"
        elif "scatter" in spec_lower or " vs " in spec_lower or "relationship" in spec_lower:
            chart_type = "scatter"
        elif "correlation" in spec_lower or "heatmap" in spec_lower:
            chart_type = "correlation"
        elif "bar" in spec_lower or "count" in spec_lower:
            chart_type = "bar"
        elif "pie" in spec_lower:
            chart_type = "pie"
        elif "box" in spec_lower or "outlier" in spec_lower:
            chart_type = "boxplot"
        elif "kde" in spec_lower or "density" in spec_lower:
            chart_type = "kde"
        
        # Try to extract column names
        columns = []
        for col in df.columns:
            if col.lower() in spec_lower:
                columns.append(col)
        
        return {
            "chart_type": chart_type,
            "columns": columns
        }
