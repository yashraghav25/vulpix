import os
import pandas as pd
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from typing import Dict, Any, List, Optional
from .storage import get_storage

class BaseToolAgent:
    """Base class for intelligent tool agents with dataset upload to LLM"""
    
    def __init__(self):
        self.storage = get_storage()
        self.llm = self._get_llm()

    def _get_llm(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment")
        return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=api_key, temperature=0)

    def analyze_dataset(self, dataset_id: str) -> Dict[str, Any]:
        """Load and analyze dataset characteristics (basic stats)"""
        try:
            df = self.storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")
            return {
                "row_count": len(df),
                "column_count": len(df.columns),
                "numeric_cols": list(df.select_dtypes(include=['number']).columns),
                "categorical_cols": list(df.select_dtypes(include=['object', 'category']).columns),
                "missing_ratio": df.isnull().sum().sum() / (len(df) * len(df.columns)) if len(df) > 0 else 0,
                "columns": list(df.columns)
            }
        except Exception as e:
            return {"error": f"Failed to analyze dataset: {str(e)}"}

    def get_dataset_context(self, dataset_id: str, sample_rows: int = 50) -> str:
        """
        Get rich dataset context to send to LLM.
        Includes: sample rows, column stats, value distributions, data types.
        This gives the LLM actual data to make informed decisions.
        """
        try:
            df = self.storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")
            
            context_parts = []
            
            # 1. Basic info
            context_parts.append(f"Dataset: {len(df)} rows × {len(df.columns)} columns")
            
            # 2. Column types and stats
            context_parts.append("\n## Column Information:")
            for col in df.columns:
                dtype = str(df[col].dtype)
                missing = df[col].isnull().sum()
                missing_pct = (missing / len(df)) * 100 if len(df) > 0 else 0
                
                if pd.api.types.is_numeric_dtype(df[col]):
                    stats = f"min={df[col].min():.2f}, max={df[col].max():.2f}, mean={df[col].mean():.2f}"
                    context_parts.append(f"- {col} ({dtype}): {stats}, missing={missing_pct:.1f}%")
                else:
                    unique = df[col].nunique()
                    top_vals = df[col].value_counts().head(3).to_dict()
                    context_parts.append(f"- {col} ({dtype}): {unique} unique, top={top_vals}, missing={missing_pct:.1f}%")
            
            # 3. Sample rows (head)
            context_parts.append(f"\n## Sample Data (first {min(sample_rows, len(df))} rows):")
            sample_df = df.head(sample_rows)
            context_parts.append(sample_df.to_string(index=False, max_colwidth=50))
            
            # 4. Class distribution for categorical columns (useful for balancing)
            context_parts.append("\n## Value Distributions:")
            for col in df.select_dtypes(include=['object', 'category']).columns:
                if df[col].nunique() <= 20:  # Only show for reasonable cardinality
                    dist = df[col].value_counts().to_dict()
                    context_parts.append(f"- {col}: {dist}")
            
            # 5. Missing value pattern
            missing_cols = df.columns[df.isnull().any()].tolist()
            if missing_cols:
                context_parts.append(f"\n## Columns with missing values: {missing_cols}")
            
            return "\n".join(context_parts)
            
        except Exception as e:
            return f"Error loading dataset: {str(e)}"

    def get_decision(self, prompt: str) -> Dict[str, Any]:
        """Invoke LLM and parse JSON response"""
        parser = JsonOutputParser()
        chain = self.llm | parser
        return chain.invoke(prompt)
    
    def get_decision_with_data(self, dataset_id: str, prompt: str) -> Dict[str, Any]:
        """
        Get LLM decision with full dataset context.
        Use this for better hyperparameter decisions based on actual data.
        """
        context = self.get_dataset_context(dataset_id)
        full_prompt = f"""
{context}

---

{prompt}
"""
        return self.get_decision(full_prompt)

