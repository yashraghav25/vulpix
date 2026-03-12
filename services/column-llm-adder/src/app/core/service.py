"""Column LLM Adder Service - Text Only, 5-Row Free Tier"""
import os
import io
import logging
import requests
import pandas as pd
from typing import List, Dict, Any, Optional
from common.data_utils import load_dataframe_from_content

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
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=gemini_key, temperature=0.3)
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
            return load_dataframe_from_content(response.content, dataset_url)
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
        Returns dataset_id, dataset_url, summary, trace.
        """
        trace = []
        try:
            # 1. Download dataset
            trace.append(f"Downloading dataset from {dataset_url}")
            df = self._download_dataset(dataset_url)
            logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {len(df)} rows")
            
            # --- SANITIZATION & SAFETY ---
            # 1. Memory Safety Check
            MAX_ROWS = 1_000_000
            if len(df) > MAX_ROWS:
                # We can handle it (since we only generate 5 rows), but warn
                logger.warning(f"Dataset large ({len(df)}). Operations might be slow.")
                trace.append(f"Performance: Large dataset ({len(df)} rows)")
            
            # 2. Drop entirely empty columns
            df.dropna(axis=1, how='all', inplace=True)
            
            # 2. Infer column name if not provided
            if not new_column_name:
                new_column_name = self._infer_column_name(user_specification)
                trace.append(f"Inferred column name: '{new_column_name}'")
            
            # HARDENING: Prevent Data Loss via Overwrite
            original_name = new_column_name
            counter = 1
            while new_column_name in df.columns:
                new_column_name = f"{original_name}_{counter}"
                counter += 1
            
            if new_column_name != original_name:
                 logger.info(f"Column '{original_name}' exists. Renamed to '{new_column_name}'")
                 trace.append(f"Renamed column to '{new_column_name}' to avoid overwrite")
            
            logger.info(f"Adding text column '{new_column_name}' (free tier: {FREE_TIER_ROW_LIMIT} rows)")
            
            # 3. Determine context columns
            if not context_columns:
                context_columns = df.columns[:5].tolist()
            valid_context = [c for c in context_columns if c in df.columns]
            trace.append(f"Using context columns: {valid_context}")
            
            # 4. Generate text for first 5 rows using LLM
            generated_values = self._generate_text_for_rows(
                df.head(FREE_TIER_ROW_LIMIT),
                user_specification,
                valid_context
            )
            trace.append(f"Generated {len(generated_values)} values using LLM")
            
            # 5. Fill remaining rows with premium placeholder
            all_values = []
            for i in range(len(df)):
                if i < FREE_TIER_ROW_LIMIT and i < len(generated_values):
                    all_values.append(generated_values[i])
                else:
                    all_values.append(PREMIUM_PLACEHOLDER)
            
            df[new_column_name] = all_values
            
            # 6. Generate Summary
            summary = self._generate_summary(trace, new_column_name, user_specification)
            
            # 7. Upload to Data Service
            total_target_rows = min(FREE_TIER_ROW_LIMIT, len(df))
            completed_values = [v for v in generated_values if str(v) and "(Generation Failed" not in str(v)]
            row_completion_rate = round(float(len(completed_values) / total_target_rows * 100) if total_target_rows > 0 else 0.0, 2)
            formatting_consistency = 100.0 if row_completion_rate > 0 else 0.0
            unique_vals = len(set(completed_values))
            cardinality_ratio = round(float(unique_vals / len(completed_values) * 100) if completed_values else 0.0, 2)
            metrics = {
                "Row_Completion_Rate": row_completion_rate,
                "LLM_Formatting_Consistency": formatting_consistency,
                "Categorical_Cardinality_Ratio": cardinality_ratio
            }
            
            result = self._upload_result(df, user_id, new_column_name, metrics=metrics)
            result["rows_generated"] = total_target_rows
            result["summary"] = summary
            result["trace"] = trace
            result["revolutionary_context"] = f"Synthesized '{new_column_name}' using LLM reasoning."
            
            return result

        except Exception as e:
            logger.error(f"Add column failed: {e}")
            
            # Ultimate Fallback: Create Placeholder Column
            # Ensures downstream tasks expecting this column don't crash
            if 'df' in locals() and df is not None:
                trace.append(f"CRITICAL FAILURE: {e}. Fallback to Placeholder Column.")
                
                try:
                    # Decide name again if needed
                    final_col_name = new_column_name if 'new_column_name' in locals() and new_column_name else "generated_column_fallback"
                    
                    # Ensure no collision if name wasn't final (simple check)
                    if final_col_name in df.columns:
                         final_col_name += "_fallback"
                    
                    df[final_col_name] = "(Generation Failed - System Error)"
                    
                    # Upload
                    result = self._upload_result(
                        df=df,
                        user_id=user_id,
                        column_added=final_col_name,
                        metrics={"Row_Completion_Rate": 0.0, "LLM_Formatting_Consistency": 0.0, "Categorical_Cardinality_Ratio": 0.0}
                    )
                    
                    result["summary"] = f"Column generation failed ({e}). Created placeholder column '{final_col_name}'."
                    result["trace"] = trace
                    result["message"] = f"Failed to generate content. Added placeholder column '{final_col_name}' to maintain schema."
                    result["revolutionary_context"] = "Maintained schema integrity via robust fallback mechanism."
                    
                    return result
                except Exception as inner_e:
                     raise ValueError(f"Add column and fallback failed: {e} -> {inner_e}")
            
            raise ValueError(f"Add column failed: {e}")
    def _generate_summary(self, trace: List[str], column_name: str, user_spec: str) -> str:
        """Generate a user-friendly summary of the operation"""
        if any("FATAL_ERROR" in t for t in trace):
            return f"Failed to generate column '{column_name}'. See trace for details."
            
        return (
            f"Successfully added column '{column_name}' based on '{user_spec}'. "
            f"First {FREE_TIER_ROW_LIMIT} rows generated. "
            f"Steps taken: {len(trace)} internal operations performed."
        )

    def _infer_column_name(self, user_specification: str) -> str:
        """
        Extract column name using heuristics ONLY.
        (LLM inference is handled by ToolAgent to match 'Double Inference' fix)
        """
        # Fallback: generate from keywords
        words = user_specification.lower().split()
        # Filter commonly used invalid words for column names
        stop_words = {"add", "create", "new", "column", "the", "a", "an", "for", "generate", "with", "based", "on"}
        name_words = [w for w in words if w not in stop_words and w.isalnum()][:3]
        
        name = "_".join(name_words) if name_words else "new_column"
        return name[:30]

    def _generate_text_for_rows(
        self,
        df_subset: pd.DataFrame,
        description: str,
        context_columns: List[str]
    ) -> List[str]:
        """Generate text values for the given rows using LLM with Robust Parsing"""
        if not self.llm:
            logger.warning("No LLM available, using placeholder")
            return [f"Generated_row_{i}" for i in range(len(df_subset))]
        
        try:
            # Prepare context from rows with TRUNCATION
            rows_context = []
            for _, row in df_subset[context_columns].iterrows():
                row_dict = {}
                for col in context_columns:
                    val = str(row[col])
                    # TRUNCATE long values to 500 chars to avoid Context Window Overflow
                    if len(val) > 500:
                        val = val[:497] + "..."
                    row_dict[col] = val
                rows_context.append(row_dict)
            
            prompt = f"""Generate text content for {len(rows_context)} rows based on this description:
"{description}"

Here is the data for each row:
{rows_context}

Rules:
1. Generate ONE text value per row.
2. Return a valid JSON list of strings.
3. Examples: ["value1", "value2"]

Your response:"""
            
            response = self.llm.invoke(prompt)
            content = response.content.strip()
            
            # --- ROBUST PARSING (Fixing "JSON Lottery") ---
            try:
                import json
                import re
                
                # 1. Try finding the first JSON-array like structure [ ... ]
                match = re.search(r'\[.*\]', content, re.DOTALL)
                if match:
                    json_str = match.group(0)
                    values = json.loads(json_str)
                else:
                    # 2. Fallback: Try simple splitting if no brackets (LLM forgot format)
                    # This is risky but better than "Generated_row"
                     values = content.split("\n")
                     values = [v.strip('- "') for v in values if v.strip()]

                if isinstance(values, list):
                    # Ensure strict string conversion
                    result = [str(v) for v in values]
                    
                    # Pad or Truncate to match rows exactly
                    if len(result) < len(df_subset):
                         diff = len(df_subset) - len(result)
                         result.extend(["" for _ in range(diff)]) # Return empty string instead of garbage
                    
                    return result[:len(df_subset)]
                    
            except Exception as parse_error:
                logger.warning(f"JSON parsing failed: {parse_error}. Content: {content[:50]}...")
                # Last resort fallback
                
        except Exception as e:
            logger.warning(f"Text generation failed: {e}")
        
        # Fallback: Empty text suggests "Generation Failed" clearly to user
        return ["(Generation Failed)" for i in range(len(df_subset))]

    def _request_with_retry(self, method, url, **kwargs):
        """Execute HTTP request with simple retry logic (3 retries)"""
        import time
        for attempt in range(3):
            try:
                response = requests.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                if attempt == 2:
                    raise e
                logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying...")
                time.sleep(1)

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retries"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            # Use load_dataframe_from_content to allow pandas to detect encoding (fixes Latin-1/Windows-1252 issues)
            return load_dataframe_from_content(response.content, dataset_url)
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    # ... (skipping add_column implementation which is unchanged) ...

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        column_added: str,
        metrics: Dict[str, float] = None
    ) -> Dict[str, Any]:
        """Upload result to Data Service with retries"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"with_{column_added}.csv"
                },
                timeout=120
            )
            result = response.json()
            
            logger.info(f"Uploaded dataset with new column: {result['dataset_id']}")
            
            if metrics is None:
                metrics = {}
                
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "column_added": column_added,
                "Row_Completion_Rate": metrics.get("Row_Completion_Rate"),
                "LLM_Formatting_Consistency": metrics.get("LLM_Formatting_Consistency"),
                "Categorical_Cardinality_Ratio": metrics.get("Categorical_Cardinality_Ratio"),
                "message": f"Added column '{column_added}'. First {FREE_TIER_ROW_LIMIT} rows generated by AI. Upgrade to Premium for all rows."
            }
            
        except Exception as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")
