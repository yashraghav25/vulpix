"""Tool Agent for Row Extension - LLM-enhanced with heuristic fallback"""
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


class RowExtensionToolAgent:
    """Intelligent agent for Row Extension - infers target_size, method, noise_level"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. target_size - total rows desired
        2. method - bootstrap, noise, hybrid, generator
        3. noise_level - for noise methods
        """
        user_specification = user_specification or ""
        try:
            # Download sample for analysis
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = load_dataframe_from_content(response.content, dataset_url, nrows=500)
            
            current_size = len(df)
            
            # Try LLM-based decision first
            if self.llm and user_specification:
                llm_result = self._llm_analyze(user_specification, df, current_size)
                if llm_result:
                    return llm_result
            
            # Fall back to heuristics
            return self._heuristic_analyze(user_specification, current_size)
            
        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using defaults")
            return {"target_size": None, "method": "generator", "generator_type": "tvae", "noise_level": 0.1}

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame,
        current_size: int
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide extension parameters"""
        try:
            numeric_cols = len(df.select_dtypes(include=['number']).columns)
            cat_cols = len(df.select_dtypes(include=['object', 'category']).columns)
            
            prompt = f"""Decide how to extend this dataset based on user request.

## User Request
"{user_specification}"

## Dataset Info
- Current rows: {current_size}
- Numeric columns: {numeric_cols}
- Categorical columns: {cat_cols}

## Options
target_size: Total rows desired (integer). If user says "double" → {current_size * 2}. If "add 1000" → {current_size + 1000}

method (IN ORDER OF PREFERENCE):
- generator: **ALWAYS PREFERRED** - Uses Genuity AI generators for highest quality synthetic data
- hybrid: Bootstrap + noise (fallback if generator explicitly unwanted)
- noise: Add Gaussian noise (fast, for numeric-only data)
- bootstrap: Simple resampling (fastest, lowest quality)

IMPORTANT: Default to "generator" unless user explicitly requests simpler methods.

generator_type (ONLY if method=generator, let LLM analyze dataset characteristics):
- tvae: Best for small datasets (<1000 rows), mixed types, accepts raw DataFrame directly
- ctgan: Best for small-medium datasets, highest quality, handles complex distributions
- tabudiff: Best for medium datasets, diffusion models, very high fidelity
- copula: Best for large datasets (5000+), fastest, good correlation preservation

Choose generator_type based on: dataset size, numeric vs categorical ratio, complexity needs.

noise_level: 0.05-0.2 (only used for noise/hybrid)

## Output
Respond with ONLY a JSON object (no markdown):
{{"target_size": 2000, "method": "generator", "generator_type": "ctgan", "noise_level": 0.1}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            import json
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            result = json.loads(content)
            result.setdefault("method", "bootstrap")
            result.setdefault("noise_level", 0.1)
            
            logger.info(f"LLM decision: {result}")
            return result
            
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
            return None

    def _heuristic_analyze(
        self,
        user_specification: str,
        current_size: int
    ) -> Dict[str, Any]:
        """Heuristic-based parameter selection - defaults to generator"""
        spec_lower = user_specification.lower()
        
        # Determine target size
        target_size = None
        if "double" in spec_lower:
            target_size = current_size * 2
        elif "triple" in spec_lower:
            target_size = current_size * 3
        else:
            # Try to extract number
            import re
            numbers = re.findall(r'\b(\d+)\b', spec_lower)
            if numbers:
                num = int(numbers[0])
                if num < current_size:
                    target_size = current_size + num  # "add 1000"
                else:
                    target_size = num  # "extend to 5000"
        
        # Determine method - DEFAULT TO GENERATOR (highest quality)
        method = "generator"  # CHANGED: default is now generator
        
        # Only use simpler methods if explicitly requested
        if "bootstrap" in spec_lower or "resample" in spec_lower:
            method = "bootstrap"
        elif "noise" in spec_lower and "hybrid" not in spec_lower:
            method = "noise"
        elif "hybrid" in spec_lower or "mix" in spec_lower:
            method = "hybrid"
        # generator is already default - no need to check
        
        # Determine noise level
        noise_level = 0.1
        if "subtle" in spec_lower or "light" in spec_lower:
            noise_level = 0.05
        elif "heavy" in spec_lower or "strong" in spec_lower:
            noise_level = 0.2
        
        # Determine generator_type (LLM should decide, but heuristic fallback)
        generator_type = "tvae"  # Default: TVAE is safest (accepts raw DataFrame)
        if "ctgan" in spec_lower:
            generator_type = "ctgan"
        elif "tabudiff" in spec_lower or "diffusion" in spec_lower:
            generator_type = "tabudiff"
        elif "copula" in spec_lower or "fast" in spec_lower:
            generator_type = "copula"
        
        return {
            "target_size": target_size,
            "method": method,
            "generator_type": generator_type,
            "noise_level": noise_level
        }
