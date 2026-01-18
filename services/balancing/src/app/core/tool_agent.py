"""Tool Agent for Balancing Service - Infers target_column and strategy"""
import os
import logging
import pandas as pd
import re
from typing import Dict, Any

logger = logging.getLogger(__name__)


class BalancingToolAgent:
    """Intelligent agent that infers target column and balancing strategy"""

    def analyze_and_decide(
        self,
        dataset_url: str,
        user_specification: str
    ) -> Dict[str, Any]:
        """
        Analyze dataset and user specification to determine:
        1. target_column - which column to balance
        2. strategy - which balancing approach to use
        """
        try:
            # Download sample for analysis
            df = pd.read_csv(dataset_url, nrows=1000)
            columns = df.columns.tolist()

            # 1. Infer target column from user specification
            target_column = self._infer_target_column(user_specification, df)

            # 2. Analyze dataset characteristics
            if target_column and target_column in df.columns:
                counts = df[target_column].value_counts()
                imbalance_ratio = counts.max() / counts.min() if counts.min() > 0 else float('inf')
                n_classes = len(counts)
            else:
                imbalance_ratio = 1.0
                n_classes = 0

            # 3. Determine strategy
            strategy = self._determine_strategy(
                user_specification,
                imbalance_ratio,
                len(df),
                df
            )

            logger.info(f"Decision: target={target_column}, strategy={strategy}, imbalance_ratio={imbalance_ratio:.2f}")

            return {
                "target_column": target_column,
                "strategy": strategy,
                "imbalance_ratio": imbalance_ratio,
                "n_classes": n_classes
            }

        except Exception as e:
            logger.warning(f"Analysis failed ({e}), using defaults")
            return {
                "target_column": self._guess_target_from_spec(user_specification),
                "strategy": "simple_oversample"
            }

    def _infer_target_column(self, user_specification: str, df: pd.DataFrame) -> str:
        """Infer target column from user specification and dataset."""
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
        df: pd.DataFrame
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
