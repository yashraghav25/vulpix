"""Tool Agent for EDA Service - Decides analysis strategy using LLM"""
import os
import logging
import pandas as pd
import json
import re
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def get_llm():
    """Get LLM instance - supports OpenAI and Gemini"""
    # Optimized for "User specification parsing" - need smart model
    
    # Try OpenAI first (usually better instruction following)
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.1)
        except ImportError:
            pass
    
    # Try Gemini
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            pass
    
    logger.warning("No LLM available for EDA Tool Agent")
    return None


class EDAToolAgent:
    """Intelligent agent that decides which EDA analyses to perform based on user request"""

    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str],
        df_preview: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Decide which analyses and plots to generate.
        Returns a dict with 'analyses', 'plots', 'focus_columns', 'llm_reason'.
        """
        user_specification = user_specification or "full overview"
        
        # 1. Try LLM Analysis
        if self.llm:
            decision = self._llm_decide(user_specification, df_preview)
            if decision:
                return decision
        
        # 2. Fallback to Heuristics
        return self._heuristic_decide(user_specification, df_preview)

    def _llm_decide(self, user_specification: str, df: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """Use LLM to interpret user request"""
        try:
            # Build column context
            columns_desc = []
            for col in df.columns[:50]: # Limit columns to avoiding context overflow
                dtype = str(df[col].dtype)
                nunique = df[col].nunique()
                columns_desc.append(f"- {col}: {dtype}, {nunique} unique")
            
            prompt = f"""You are an expert Data Analyst Copilot. 
Your goal is to plan an Exploratory Data Analysis (EDA) report based on the user's request and the dataset schema.

## User Request
"{user_specification}"

## Dataset ({len(df)} rows, {len(df.columns)} cols)
{chr(10).join(columns_desc)}

## Available Analyses (Select relevant ones)
- "summary": Basic stats (count, mean, std)
- "correlation": Correlation matrix (heatmap)
- "missingness": Missing value analysis
- "distribution": Histograms/Boxplots for numeric cols
- "outliers": Outlier detection
- "categorical": Bar charts for categorical cols
- "time_series": Line plots (if date column exists)

## Available Plots (Select relevant ones)
- "heatmap": Correlation heatmap
- "pairplot": Pairwise scatter plots (limit to 5 cols)
- "histogram": Distribution of numeric cols
- "boxplot": Outliers/Distribution
- "barplot": Counts of categorical values

## Output Format (JSON ONLY)
{{
  "analyses": ["summary", "correlation", ...],
  "plots": ["heatmap", "histogram"],
  "focus_columns": ["col1", "col2"], // Empty list [] means "all relevant"
  "reason": "User asked for X so I included Y"
}}

## Guidelines
- If user asks for "full overview", include everything relevant.
- If user asks about specific columns (e.g. "check age"), put them in "focus_columns".
- If identifying "target" for ML, recommend "correlation" and "distribution".
"""
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            # Robust JSON extraction
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                json_str = match.group(0)
                decision = json.loads(json_str)
                # Normalize keys
                return {
                    "analyses": decision.get("analyses", ["summary"]),
                    "plots": decision.get("plots", []),
                    "focus_columns": decision.get("focus_columns", []),
                    "reason": decision.get("reason", "LLM Decision")
                }
            
        except Exception as e:
            logger.warning(f"LLM decision failed: {e}")
        
        return None

    def _heuristic_decide(self, spec: str, df: pd.DataFrame) -> Dict[str, Any]:
        """Fallback logic based on keywords"""
        spec = spec.lower()
        analyses = ["summary", "narrative"] # Always include summary/narrative
        plots = []
        focus_columns = []

        # Keywords
        if "corr" in spec or "relationship" in spec:
            analyses.append("correlation")
            plots.append("heatmap")
        
        if "dist" in spec or "spread" in spec or "hist" in spec:
            analyses.append("distribution")
            plots.append("histogram")
            plots.append("boxplot")
        
        if "outlier" in spec or "anomal" in spec:
            analyses.append("outliers")
            plots.append("boxplot")

        if "missing" in spec or "null" in spec:
            analyses.append("missingness")

        # "Full" or "Overview" -> Do everything sensible
        if "full" in spec or "overview" in spec or "analy" in spec:
            analyses = ["summary", "correlation", "missingness", "distribution", "outliers", "narrative"]
            plots = ["heatmap", "histogram", "boxplot"]

        # Infer focus columns (naive match)
        for col in df.columns:
            if col.lower() in spec:
                focus_columns.append(col)

    def generate_insights(self, spec: str, analyses_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate deep, actionable insights from the raw statistical results using an LLM.
        Falls back to a heuristic summary if the LLM is unavailable or fails.
        """
        if self.llm:
            try:
                # Prepare context
                stats_summary = {}
                if "missingness" in analyses_results:
                    stats_summary["High Missing Columns"] = analyses_results["missingness"].get("high_missing_columns", [])
                if "correlation" in analyses_results:
                    stats_summary["Strong Correlations"] = analyses_results["correlation"].get("strong_correlations", [])
                if "outliers" in analyses_results:
                    o = analyses_results["outliers"].get("outliers", {})
                    stats_summary["Outlier Counts (>5%)"] = {col: data for col, data in o.items() if data.get("percent", 0) > 5}

                prompt = f"""You are a Senior Data Scientist analyzing a newly uploaded dataset.
Your goal is to provide high-value, actionable business insights and notable data patterns based on statistical findings.

## User Objective
"{spec}"

## Statistical Findings
{json.dumps(stats_summary, indent=2)}

## Task
Based heavily on the Statistical Findings provided, write 3 to 5 bullet points of insightful narrative.
Do not just state the numbers (e.g. avoid "X and Y have a 0.8 correlation"). Instead, explain *what that means* for the analysis or business.
If there are data warnings (like high missingness or bizarre outliers), highlight them as "Data Integrity Warnings".

Output valid JSON ONLY in this exact structure:
{{
  "insights": [
    "Insight 1...",
    "Insight 2...",
    "Insight 3..."
  ]
}}
"""
                response = self.llm.invoke(prompt)
                content = response.content.strip()
                
                # Robust JSON extraction
                match = re.search(r'\{.*\}', content, re.DOTALL)
                if match:
                    json_str = match.group(0)
                    decision = json.loads(json_str)
                    if "insights" in decision and isinstance(decision["insights"], list):
                        return {"insights": decision["insights"]}
            except Exception as e:
                logger.warning(f"LLM insight generation failed: {e}")

        # Fallback Heuristic
        return self._heuristic_insights(analyses_results)

    def _heuristic_insights(self, analyses_results: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback logic for insights generation"""
        insights = []
        if "missingness" in analyses_results:
             high = analyses_results["missingness"].get("high_missing_columns", [])
             if high: insights.append(f"Data quality warning: High missingness detected in {', '.join(high)}.")
        
        if "correlation" in analyses_results:
            strong = analyses_results["correlation"].get("strong_correlations", [])
            if strong:
                top = strong[0]
                insights.append(f"Key statistical relationship found: {top['col1']} demonstrates a strong correlation ({top['correlation']}) with {top['col2']}.")
                
        if "outliers" in analyses_results:
            o = analyses_results["outliers"].get("outliers", {})
            high_outliers = [col for col, data in o.items() if data.get("percent", 0) > 10]
            if high_outliers:
                 insights.append(f"Notable variance: {', '.join(high_outliers)} contain over 10% outlier values, which may skew standard models.")

        if not insights:
            insights.append("Baseline statistical analysis completed successfully without raising any major structural flags.")

        return {"insights": insights}
