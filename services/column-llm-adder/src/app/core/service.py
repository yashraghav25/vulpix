"""Column LLM Adder Service - Text Only, 5-Row Free Tier"""
import os
import io
import logging
import requests
import pandas as pd
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# Free tier limit
FREE_TIER_ROW_LIMIT = 5
PREMIUM_PLACEHOLDER = "[Premium required for LLM-generated content]"


def get_llm():
    """Get LLM instance - supports OpenAI and Gemini"""
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.3)
        except ImportError:
            logger.warning("langchain_openai not installed")
            return None
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0.3)
        except ImportError:
            logger.warning("langchain_google_genai not installed")
            return None
    
    return None


class ColumnLLMService:
    """Service to add TEXT columns using LLM - 5 rows free, rest needs premium"""
    
    def __init__(self):
        self.llm = get_llm()

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def add_column(
        self,
        dataset_url: str,
        user_id: str,
        user_specification: str,
        new_column_name: Optional[str] = None,
        context_columns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Add a new LLM-generated TEXT column to a dataset.
        
        - Downloads from GCS URL
        - Generates text for FIRST 5 ROWS only (free tier)
        - Remaining rows get placeholder text
        - Uploads to Data Service
        
        Returns dataset_id and dataset_url for orchestrator.
        """
        # 1. Download dataset
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
        
        # 2. Infer column name if not provided
        if not new_column_name:
            new_column_name = self._infer_column_name(user_specification)
        
        logger.info(f"Adding text column '{new_column_name}' (free tier: {FREE_TIER_ROW_LIMIT} rows)")
        
        # 3. Determine context columns
        if not context_columns:
            context_columns = df.columns[:5].tolist()
        valid_context = [c for c in context_columns if c in df.columns]
        
        # 4. Generate text for first 5 rows using LLM
        generated_values = self._generate_text_for_rows(
            df.head(FREE_TIER_ROW_LIMIT),
            user_specification,
            valid_context
        )
        
        # 5. Fill remaining rows with premium placeholder
        all_values = []
        for i in range(len(df)):
            if i < FREE_TIER_ROW_LIMIT and i < len(generated_values):
                all_values.append(generated_values[i])
            else:
                all_values.append(PREMIUM_PLACEHOLDER)
        
        df[new_column_name] = all_values
        
        # 6. Upload to Data Service
        result = self._upload_result(df, user_id, new_column_name)
        result["rows_generated"] = min(FREE_TIER_ROW_LIMIT, len(df))
        
        return result

    def _infer_column_name(self, user_specification: str) -> str:
        """Extract or generate column name from user specification"""
        if self.llm:
            try:
                prompt = f"""Extract a column name from this request. Return ONLY the column name (snake_case, lowercase, max 30 chars).

Request: "{user_specification}"

Column name:"""
                response = self.llm.invoke(prompt)
                name = response.content.strip().lower().replace(" ", "_")
                # Sanitize
                name = ''.join(c if c.isalnum() or c == '_' else '' for c in name)
                if name:
                    return name[:30]
            except Exception as e:
                logger.warning(f"LLM column name inference failed: {e}")
        
        # Fallback: generate from keywords
        words = user_specification.lower().split()[:3]
        name = "_".join(words) if words else "new_column"
        return name[:30]

    def _generate_text_for_rows(
        self,
        df_subset: pd.DataFrame,
        description: str,
        context_columns: List[str]
    ) -> List[str]:
        """Generate text values for the given rows using LLM"""
        if not self.llm:
            logger.warning("No LLM available, using placeholder")
            return [f"Generated_row_{i}" for i in range(len(df_subset))]
        
        try:
            # Prepare context from rows
            rows_context = df_subset[context_columns].to_dict(orient='records')
            
            prompt = f"""Generate text content for {len(rows_context)} rows based on this description:
"{description}"

Here is the data for each row:
{rows_context}

Rules:
1. Generate ONE text value per row
2. Use the row data as context
3. Keep each value concise (1-2 sentences max)

Return a JSON list of {len(rows_context)} strings. ONLY the JSON list, nothing else.
Example: ["text for row 1", "text for row 2", "text for row 3"]

Your response:"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            # Parse JSON
            import json
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            
            values = json.loads(content)
            if isinstance(values, list):
                result = [str(v) for v in values]
                logger.info(f"LLM generated {len(result)} text values")
                return result
                
        except Exception as e:
            logger.warning(f"Text generation failed: {e}")
        
        # Fallback
        return [f"Generated_row_{i}" for i in range(len(df_subset))]

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        column_added: str
    ) -> Dict[str, Any]:
        """Upload result to Data Service"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = requests.post(
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"with_{column_added}.csv"
                },
                timeout=120
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded dataset with new column: {result['dataset_id']}")
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "column_added": column_added,
                "message": f"Added column '{column_added}'. First {FREE_TIER_ROW_LIMIT} rows generated by AI. Upgrade to Premium for all rows."
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")
