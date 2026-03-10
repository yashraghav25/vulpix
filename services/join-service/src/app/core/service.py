"""Core Join Service Logic — completes VulChat's skeleton with real Pandas merge"""
import os
import io
import logging
import requests
import pandas as pd
from typing import Dict, Any, List
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)

DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


# =============================================================================
# LLM HELPER — Vulpix pattern (Gemini first, OpenAI fallback)
# =============================================================================

def get_llm():
    """Get LLM for join-key detection."""
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(
                model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0
            )
        except ImportError:
            pass

    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0)

    return None


# =============================================================================
# DATASET DOWNLOAD
# =============================================================================

def _download_dataset(dataset_url: str) -> pd.DataFrame:
    """Download dataset from GCS signed URL."""
    try:
        resp = requests.get(dataset_url, timeout=120)
        resp.raise_for_status()
        return load_dataframe_from_content(resp.content, dataset_url)
    except Exception as e:
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# JOIN KEY DETECTION
# =============================================================================

def _decide_join_params(
    dfs: List[pd.DataFrame], user_specification: str
) -> Dict[str, Any]:
    """Use LLM to determine join keys and join type."""
    llm = get_llm()

    schemas = []
    for i, df in enumerate(dfs):
        cols = list(df.columns)
        schemas.append(f"Dataset {i+1}: columns = {cols}")

    prompt = f"""Given these datasets, decide how to join them based on the user's request.

{chr(10).join(schemas)}

User Request: {user_specification}

Return ONLY a JSON object:
{{
  "join_keys": ["id"],
  "join_type": "inner",
  "reasoning": "Both datasets have an 'id' column"
}}

join_type must be one of: inner, left, right, outer.
join_keys must be column names that exist in ALL datasets.
"""

    if llm:
        try:
            from langchain_core.output_parsers import JsonOutputParser
            parser = JsonOutputParser()
            result = (llm | parser).invoke(prompt)
            if "join_keys" in result and "join_type" in result:
                return result
        except Exception as e:
            logger.warning(f"LLM join decision failed: {e}, using fallback")

    # Fallback — find common columns
    common = set(dfs[0].columns)
    for df in dfs[1:]:
        common &= set(df.columns)

    if not common:
        raise ValueError("No common columns found. Specify join keys in your request.")

    return {
        "join_keys": list(common)[:1],
        "join_type": "inner",
        "reasoning": "Fallback: using first common column",
    }


# =============================================================================
# MAIN SERVICE CLASS
# =============================================================================

class JoinService:
    """Join Service — merges 2-3 datasets using Pandas."""

    MAX_DATASETS = 3

    def _request_with_retry(self, method, url, **kwargs):
        """HTTP request with 3 retries."""
        import time
        for attempt in range(3):
            try:
                resp = requests.request(method, url, **kwargs)
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                if attempt == 2:
                    raise e
                time.sleep(1)

    def join(
        self,
        dataset_urls: List[str],
        user_id: str,
        user_specification: str,
    ) -> Dict[str, Any]:
        trace = []

        # Validate
        if len(dataset_urls) < 2:
            raise ValueError("Need at least 2 datasets to join")
        if len(dataset_urls) > self.MAX_DATASETS:
            raise ValueError(f"Maximum {self.MAX_DATASETS} datasets allowed")

        # 1. Download all datasets
        dfs = []
        for i, url in enumerate(dataset_urls):
            df = _download_dataset(url)
            dfs.append(df)
            trace.append(f"Downloaded dataset {i+1}: {len(df)} rows × {len(df.columns)} cols")

        # 2. Decide join parameters
        params = _decide_join_params(dfs, user_specification)
        keys = params["join_keys"]
        how = params.get("join_type", "inner")
        trace.append(f"Join keys: {keys}, type: {how}")

        # 3. Perform join
        result_df = dfs[0]
        for i, df in enumerate(dfs[1:], start=2):
            result_df = pd.merge(result_df, df, on=keys, how=how, suffixes=("", f"_{i}"))
            trace.append(f"Joined with dataset {i}: now {len(result_df)} rows")

        trace.append(f"Final: {len(result_df)} rows × {len(result_df.columns)} cols")

        # 4. Upload to Data Service
        csv_data = result_df.to_csv(index=False)
        response = self._request_with_retry(
            "POST",
            f"{DATA_SERVICE_URL}/upload",
            data={
                "user_id": user_id,
                "data": csv_data,
                "filename": f"joined_{how}_{'_'.join(keys)}.csv",
            },
            timeout=120,
        )
        upload_result = response.json()
        trace.append(f"Uploaded joined dataset: {upload_result.get('dataset_id')}")

        return {
            "dataset_url": upload_result.get("dataset_url", ""),
            "dataset_id": upload_result.get("dataset_id", ""),
            "summary": f"Joined {len(dfs)} datasets on {keys} ({how}). Result: {len(result_df)} rows × {len(result_df.columns)} cols",
            "row_count": len(result_df),
            "column_count": len(result_df.columns),
            "trace": trace,
        }
