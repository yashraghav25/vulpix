"""Tool Agent for Balancing Service - LLM-enhanced with heuristic fallback"""
import os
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


class BalancingToolAgent:
    """Intelligent agent that infers target column and balancing strategy using LLM + heuristics"""

    def __init__(self):
        self.llm = get_llm()

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: Optional[str]
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. target_column - which column to balance (LLM-based)
        2. strategy - which balancing approach to use
        """
        user_specification = user_specification or ""
        try:
            # Download sample for analysis
            response = requests.get(dataset_url, timeout=60)
            response.raise_for_status()
            df = load_dataframe_from_content(response.content, dataset_url, nrows=1000)
            
            # 1. Infer target column using LLM (primary) or heuristics (fallback)
            target_column = self._llm_infer_target_column(user_specification, df)
            
            if not target_column:
                logger.info("LLM inference failed, falling back to heuristics")
                target_column = self._heuristic_infer_target_column(user_specification, df)

            # 2. Analyze dataset characteristics
            stats = self._get_dataset_stats(df)
            
            if target_column and target_column in df.columns:
                counts = df[target_column].value_counts()
                imbalance_ratio = counts.max() / counts.min() if counts.min() > 0 else float('inf')
                n_classes = len(counts)
            else:
                imbalance_ratio = 1.0
                n_classes = 0

            # 3. Determine strategy using LLM (Primary) or Heuristics (Fallback)
            strategy = "simple_oversample" # Default
            reason = "Default strategy"
            
            # A. Try LLM Analysis
            llm_decision = self._llm_analyze(user_specification, df, stats)
            
            if llm_decision:
                strategy = llm_decision.get("strategy", "simple_oversample")
                reason = llm_decision.get("llm_reason", "LLM decided based on dataset stats")
                # If LLM found a better target column, use it
                if llm_decision.get("target_column") and llm_decision["target_column"] in df.columns:
                     target_column = llm_decision["target_column"]
                     logger.info(f"LLM refined target column to: {target_column}")
            else:
                # B. Fallback to Heuristics
                logger.info("LLM strategy selection failed/skipped, using heuristics")
                strategy = self._determine_strategy(
                    user_specification,
                    imbalance_ratio,
                    len(df),
                    df,
                    target_column
                )
                reason = "Heuristic decision based on dataset size and keywords"

            logger.info(f"Decision: target={target_column}, strategy={strategy}, reason={reason}")

            return {
                "target_column": target_column,
                "strategy": strategy,
                "reason": reason,
                "imbalance_ratio": imbalance_ratio,
                "n_classes": n_classes
            }

        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using defaults")
            return {
                "target_column": self._guess_target_from_spec(user_specification),
                "strategy": "simple_oversample"
            }

    def _llm_infer_target_column(self, user_specification: str, df: pd.DataFrame) -> Optional[str]:
        """Use LLM to infer which column should be balanced"""
        if not self.llm:
            return None
            
        try:
            # Build column descriptions
            columns_desc = []
            for col in df.columns:
                nunique = df[col].nunique()
                dtype = str(df[col].dtype)
                
                if nunique <= 10:
                    value_counts = df[col].value_counts().to_dict()
                    columns_desc.append(f"- {col}: {dtype}, {nunique} unique, distribution: {value_counts}")
                else:
                    columns_desc.append(f"- {col}: {dtype}, {nunique} unique values")
            
            prompt = f"""You are a data scientist. A user wants to balance a dataset. 
Your task is to identify which column is the TARGET column that should be balanced.

## User Request
"{user_specification}"

## Dataset Columns
{chr(10).join(columns_desc)}

## Rules
1. The target column for balancing must be CATEGORICAL (few unique values, typically < 10)
2. Look for columns named: target, label, class, outcome, y, category, or similar
3. Consider what the user explicitly mentions
4. The last categorical column is often the target

## Output
Respond with ONLY the column name (exactly as shown above, case-sensitive).
If you cannot determine, respond with "UNKNOWN".
"""
            
            response = self.llm.invoke(prompt)
            result = response.content.strip()
            
            # Clean up response
            result = result.strip('"\'`').strip()
            
            # Validate the column exists
            if result in df.columns:
                logger.info(f"LLM inferred target column: {result}")
                return result
            elif result.upper() != "UNKNOWN":
                # Try case-insensitive match
                for col in df.columns:
                    if col.lower() == result.lower():
                        logger.info(f"LLM inferred target column (case-matched): {col}")
                        return col
            
            logger.warning(f"LLM returned invalid column: {result}")
            return None
            
        except Exception as e:
            logger.warning(f"LLM target inference failed: {e}")
            return None

    def _get_dataset_stats(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Get dataset statistics for LLM context"""
        stats = {
            "n_rows": len(df),
            "n_columns": len(df.columns),
            "columns": [],
        }
        
        for col in df.columns:
            col_info = {
                "name": col,
                "dtype": str(df[col].dtype),
                "nunique": int(df[col].nunique()),
                "null_pct": round(df[col].isnull().sum() / len(df) * 100, 1),
            }
            
            # For potential target columns, show value counts
            if df[col].nunique() <= 10:
                col_info["value_counts"] = df[col].value_counts().head(10).to_dict()
            
            stats["columns"].append(col_info)
        
        return stats

    def _llm_analyze(
        self,
        user_specification: str,
        df: pd.DataFrame,
        stats: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Use LLM to analyze and decide target column and strategy"""
        try:
            # Build prompt with dataset context
            columns_desc = []
            for col in stats["columns"]:
                desc = f"- {col['name']}: {col['dtype']}, {col['nunique']} unique values"
                if "value_counts" in col:
                    desc += f", distribution: {col['value_counts']}"
                columns_desc.append(desc)
            
            prompt = f"""You are a data balancing expert. Analyze the user request and dataset to decide:
1. Which column to balance (target_column) - look for categorical labels/classes/outcomes.
2. Which strategy to use - based on data size, type, and quality requirements.

## User Request
"{user_specification}"

## Dataset Info
- Rows: {stats['n_rows']}
- Columns: {stats['n_columns']}

## Column Details
{chr(10).join(columns_desc)}

## Expert Strategy Guidelines (Follow These):
1. **simple_oversample**:
   - Best for **Small Data (<500 rows)** (Generative models fail to learn).
   - Best for **Speed** or Baselines.
   - Good for Deep Learning.
   
2. **smote** (Synthetic Minority Over-sampling):
   - Best for **Numeric/Mixed Data** with **>500 rows**.
   - Interpolates between points. Good for linear/continuous feature spaces.
   - Robustly handled with Genuity preprocessing (never fails).
   
3. **tabudiff** (Diffusion Model):
   - Best for **Complex/High-Quality** needs with **>500 rows**.
   - Learns full distribution. Best for privacy and accuracy.
   - Slower but premium. Use if user asks for "best", "synthetic", "generative".
   
4. **simple_undersample**:
   - Best for **Massive Data (>100k rows)** where training time is key.
   - CAUTION: Loses data. Only use if explicit or data is huge.
   
5. **hybrid**:
   - Best for **Extreme Imbalance (>1:100)** or **Large Data (>50k)**.
   - Balances size vs quality.

## Decision Logic
- If rows < 500: Use `simple_oversample` (Safety).
- If rows > 500 AND mostly numeric: Use `smote`.
- If rows > 500 AND complex/categorical OR user wants "best": Use `tabudiff`.
- If precise instructions given (e.g. "use smote"), follow them.

## Output Format
Respond with ONLY a JSON object (no markdown):
{{"target_column": "column_name", "strategy": "strategy_name", "reason": "brief explanation"}}
"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            # Parse JSON response with robust regex
            import json
            import re
            
            # Extract JSON object using regex (searches for longest { ... } block)
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                json_str = match.group(0)
                result = json.loads(json_str)
            else:
                 # Fallback: try raw content if regex fails
                 result = json.loads(content)
            
            # Validate target column exists
            if result.get("target_column") not in df.columns:
                logger.warning(f"LLM suggested non-existent column: {result.get('target_column')}")
                return None
            
            # Get imbalance stats
            target = result["target_column"]
            counts = df[target].value_counts()
            imbalance_ratio = counts.max() / counts.min() if counts.min() > 0 else float('inf')
            
            logger.info(f"LLM decision: {result}")
            
            return {
                "target_column": result["target_column"],
                "strategy": result.get("strategy", "simple_oversample"),
                "imbalance_ratio": imbalance_ratio,
                "n_classes": len(counts),
                "llm_reason": result.get("reason", "")
            }
            
        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}")
            return None

    def _heuristic_infer_target_column(self, user_specification: str, df: pd.DataFrame) -> Optional[str]:
        """Infer target column from user specification and dataset using heuristics (fallback)."""
        spec_lower = user_specification.lower()
        columns = df.columns.tolist()

        # 1. Check for explicit column mentions
        for col in columns:
            if col.lower() in spec_lower:
                # Verify it's categorical (suitable for balancing)
                if df[col].nunique() < 20:
                    return col

        # 2. Look for common target column names
        common_targets = ['target', 'label', 'class', 'y', 'outcome', 'result', 'category']
        for target_name in common_targets:
            for col in columns:
                if target_name in col.lower():
                    if df[col].nunique() < 20:
                        return col

        # 3. Check for keywords indicating column
        patterns = [
            r"balance\s+(?:the\s+)?['\"]?(\w+)['\"]?",
            r"target\s+(?:column\s+)?(?:is\s+)?['\"]?(\w+)['\"]?",
            r"column\s+['\"]?(\w+)['\"]?",
        ]
        for pattern in patterns:
            match = re.search(pattern, spec_lower)
            if match:
                col_name = match.group(1)
                # Find matching column (case-insensitive)
                for col in columns:
                    if col.lower() == col_name.lower():
                        return col

        # 4. Last resort: find last categorical column (often the target)
        for col in reversed(columns):
            if df[col].nunique() < 20 and df[col].nunique() > 1:
                return col

        return None

    def _guess_target_from_spec(self, user_specification: str) -> str:
        """Extract column name from specification when we can't load data."""
        patterns = [
            r"balance\s+(?:the\s+)?['\"]?(\w+)['\"]?",
            r"target\s+(?:column\s+)?(?:is\s+)?['\"]?(\w+)['\"]?",
            r"column\s+['\"]?(\w+)['\"]?"
        ]
        for pattern in patterns:
            match = re.search(pattern, user_specification.lower())
            if match:
                return match.group(1)
        return "target"  # Default fallback

    def _determine_strategy(
        self,
        user_specification: str,
        imbalance_ratio: float,
        n_rows: int,
        df: pd.DataFrame,
        target_column: Optional[str] = None
    ) -> str:
        """Determine best balancing strategy based on user preferences and data."""
        spec_lower = user_specification.lower()

        # 1. Check for explicit strategy preference
        if "smote" in spec_lower:
            return "smote"
        elif "undersample" in spec_lower:
            return "simple_undersample"
        elif "tabudiff" in spec_lower or "synthetic" in spec_lower or "deep" in spec_lower:
            return "tabudiff"
        elif "hybrid" in spec_lower:
            return "hybrid"
        elif "oversample" in spec_lower or "simple" in spec_lower:
            return "simple_oversample"

        # 2. Check for quality preferences
        if "best" in spec_lower or "quality" in spec_lower or "accurate" in spec_lower:
            if n_rows > 500:
                return "tabudiff"
            else:
                return "smote"
        elif "fast" in spec_lower or "quick" in spec_lower:
            return "simple_oversample"

        # 3. Auto-decide based on data characteristics
        numeric_cols = df.select_dtypes(include=['number']).columns
        numeric_ratio = len(numeric_cols) / len(df.columns) if len(df.columns) > 0 else 0

        if n_rows < 500:
            return "simple_oversample"
        elif imbalance_ratio > 10:
            if numeric_ratio > 0.7:
                return "smote"
            else:
                return "tabudiff"
        elif imbalance_ratio > 3:
            return "hybrid"
        else:
            return "simple_oversample"
