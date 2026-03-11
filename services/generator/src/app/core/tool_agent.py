"""Tool Agent for Generator Service - LLM-enhanced with heuristic fallback"""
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


class GeneratorToolAgent:
    """Intelligent agent for Generator Service - infers model type and hyperparameters"""
    
    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. model_type - which generative model to use
        2. epochs - training epochs
        3. batch_size - batch size
        4. num_rows - for sampling (if applicable)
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
            logger.warning(f"Analysis failed ({e}), using defaults")
            return self._default_params(user_specification)

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to decide model type and hyperparameters"""
        try:
            # Build dataset context
            n_rows = len(df)
            n_cols = len(df.columns)
            numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
            categorical_cols = [c for c in df.columns if c not in numeric_cols]
            
            prompt = f"""You are Vulpix, an expert synthetic data generation specialist. Decide optimal generation parameters.

## User Request
"{user_specification}"

## Dataset Info
- Rows: {n_rows}
- Columns: {n_cols}
- Numeric columns: {len(numeric_cols)} ({numeric_cols[:5]}...)
- Categorical columns: {len(categorical_cols)} ({categorical_cols[:5]}...)

## Model Selection Decision Tree (FOLLOW THIS STRICTLY)

**Step 1: Does the user specify a number of rows to generate?**
- YES (e.g., "generate 500 rows", "create 2000 samples") → Go to Step 2a
- NO (e.g., "generate synthetic data", "augment my data") → Use `masked_predictor`

**Step 2a: Choose model based on dataset characteristics:**
- Dataset < 500 rows → `copula` (fast, reliable with small data)
- Dataset 500–5000 rows AND mostly numeric → `copula` (preserves correlations well)
- Dataset 500–5000 rows AND mixed types → `ctgan` (handles mixed types best)
- Dataset > 5000 rows → `copula` (fastest, scales well)

**Step 2b: User overrides (HIGHEST PRIORITY — always obey these):**
- User says "tvae" or "vae" → `tvae`
- User says "ctgan" → `ctgan`
- User says "tabudiff" or "diffusion" or "best quality" → `tabudiff`
- User says "copula" or "fast" → `copula`
- User says "masked" or "predict" → `masked_predictor`

## Hyperparameter Guidelines
Epochs based on dataset size:
- <500 rows → 200-300 epochs
- 500-2000 rows → 100-200 epochs
- 2000-10000 rows → 50-100 epochs
- >10000 rows → 10-50 epochs

Batch size: 100-500 (smaller for small datasets)

num_rows: If user specified a number, use it. If not, default to the original dataset size ({n_rows}).

## Output
Respond with ONLY a JSON object (no markdown):
{{"model_type": "copula", "epochs": 100, "batch_size": 500, "num_rows": 1000}}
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
            
            # Ensure defaults
            result.setdefault("epochs", 100)
            result.setdefault("batch_size", 500)
            
            # The user requested copula if num_rows is specified, otherwise masked_predictor
            if "num_rows" in result and result.get("num_rows"):
                result.setdefault("model_type", "copula")
            else:
                result.setdefault("model_type", "masked_predictor")
                result.setdefault("num_rows", 1000)
            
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
        n_rows = len(df)
        n_cols = len(df.columns)
        
        # Infer num_rows and base model type from spec
        import re
        match = re.search(r'(\d+)\s*(?:rows?|samples?|records?)', spec_lower)
        if match:
            num_rows = int(match.group(1))
            model_type = "copula"
        else:
            num_rows = n_rows
            model_type = "masked_predictor"
        
        # Explicit user overrides
        if "tvae" in spec_lower or "vae" in spec_lower:
            model_type = "tvae"
        elif "tabudiff" in spec_lower or "diffusion" in spec_lower or "best" in spec_lower:
            model_type = "tabudiff"
        elif "ctgan" in spec_lower:
            model_type = "ctgan"
        
        # Infer epochs
        if n_rows < 500:
            epochs = 250
        elif n_rows < 2000:
            epochs = 150
        elif n_rows < 10000:
            epochs = 75
        else:
            epochs = 30
        
        # Infer batch size
        batch_size = min(500, max(100, n_rows // 10))
        
        # num_rows already inferred above
        
        return {
            "model_type": model_type,
            "epochs": epochs,
            "batch_size": batch_size,
            "num_rows": num_rows
        }

    def _default_params(self, user_specification: Optional[str]) -> Dict[str, Any]:
        """Default parameters when we can't analyze data"""
        spec_lower = (user_specification or "").lower()
        
        import re
        match = re.search(r'(\d+)\s*(?:rows?|samples?|records?)', spec_lower)
        if match:
            num_rows = int(match.group(1))
            model_type = "copula"
        else:
            num_rows = 1000
            model_type = "masked_predictor"
            
        if "tvae" in spec_lower:
            model_type = "tvae"
        elif "tabudiff" in spec_lower:
            model_type = "tabudiff"
        elif "ctgan" in spec_lower:
            model_type = "ctgan"
        
        return {
            "model_type": model_type,
            "epochs": 100,
            "batch_size": 500,
            "num_rows": num_rows
        }

    def get_decision(self, prompt: str) -> Dict[str, Any]:
        """Simple LLM decision for sampling (extracts num_rows)"""
        if not self.llm:
            return {"num_rows": 1000}
        
        try:
            response = self.llm.invoke(prompt)
            import json
            content = response.content.strip()
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            return json.loads(content)
        except Exception:
            return {"num_rows": 1000}
