"""Core PII Service Logic — migrated from VulChat modules/security/"""
import os
import io
import logging
import requests
import pandas as pd
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


# =============================================================================
# LLM HELPER — Vulpix pattern (Gemini first, OpenAI fallback)
# =============================================================================

def get_llm():
    """Get LLM for PII column detection."""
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
        logger.info("Downloading dataset from GCS URL")
        resp = requests.get(dataset_url, timeout=120)
        resp.raise_for_status()
        return pd.read_csv(io.StringIO(resp.text))
    except Exception as e:
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# PII DETECTION — LLM-based + keyword fallback
# =============================================================================

PII_KEYWORDS = [
    "email", "phone", "ssn", "social_security", "name", "address",
    "credit_card", "password", "ip_address", "dob", "birth",
    "zipcode", "zip_code",
]


def _detect_pii_columns(df: pd.DataFrame) -> Dict[str, Any]:
    """Detect PII columns using LLM with keyword fallback."""
    llm = get_llm()

    if llm:
        col_info = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            unique = df[col].nunique()
            sample = df[col].dropna().unique()[:3].tolist()
            col_info.append(f"- {col} ({dtype}): {unique} unique. Sample: {sample}")

        prompt = f"""Analyze these dataset columns and identify which contain Personally Identifiable Information (PII).

Column Information:
{chr(10).join(col_info)}

PII includes: Names, Email, Phone, SSN, Addresses, Credit cards, IP addresses, DOB, Medical info, Financial accounts.

Return ONLY a JSON object:
{{"pii_columns": ["col1", "col2"], "reasons": {{"col1": "Contains email addresses", "col2": "Contains full names"}}}}

If no PII detected, return {{"pii_columns": [], "reasons": {{}}}}
"""

        try:
            from langchain_core.output_parsers import JsonOutputParser
            parser = JsonOutputParser()
            result = (llm | parser).invoke(prompt)
            if "pii_columns" in result:
                return result
        except Exception as e:
            logger.warning(f"LLM PII detection failed: {e}, using keyword fallback")

    # Fallback — keyword matching
    pii_columns = []
    reasons = {}
    for col in df.columns:
        col_lower = col.lower()
        for kw in PII_KEYWORDS:
            if kw in col_lower:
                pii_columns.append(col)
                reasons[col] = f"Column name contains '{kw}'"
                break

    return {"pii_columns": pii_columns, "reasons": reasons}


# =============================================================================
# MAIN SERVICE CLASS
# =============================================================================

class PIIService:
    """PII Service — detect and sanitize PII in datasets."""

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

    def detect(self, dataset_url: str) -> Dict[str, Any]:
        """Detect PII columns without modifying the dataset."""
        df = _download_dataset(dataset_url)
        result = _detect_pii_columns(df)

        pii_cols = result.get("pii_columns", [])
        return {
            "pii_detected": len(pii_cols) > 0,
            "pii_columns": pii_cols,
            "reasons": result.get("reasons", {}),
            "summary": f"Detected {len(pii_cols)} PII columns" if pii_cols else "No PII detected",
        }

    def sanitize(self, dataset_url: str, user_id: str) -> Dict[str, Any]:
        """Detect PII, remove columns, upload sanitized dataset."""
        trace = []

        # 1. Download
        df = _download_dataset(dataset_url)
        trace.append(f"Downloaded: {len(df)} rows × {len(df.columns)} cols")

        # 2. Detect PII
        detection = _detect_pii_columns(df)
        pii_cols = detection.get("pii_columns", [])
        reasons = detection.get("reasons", {})
        trace.append(f"PII columns found: {pii_cols}")

        if not pii_cols:
            return {
                "pii_detected": False,
                "pii_columns": [],
                "reasons": {},
                "columns_removed": [],
                "dataset_url": dataset_url,
                "dataset_id": "",
                "summary": "No PII detected — dataset unchanged",
                "trace": trace,
            }

        # 3. Remove PII columns
        df_clean = df.drop(columns=pii_cols, errors="ignore")
        trace.append(f"Removed {len(pii_cols)} columns: {pii_cols}")

        # 4. Upload sanitized dataset to Data Service
        csv_data = df_clean.to_csv(index=False)
        response = self._request_with_retry(
            "POST",
            f"{DATA_SERVICE_URL}/upload",
            data={
                "user_id": user_id,
                "data": csv_data,
                "filename": "sanitized_pii_removed.csv",
            },
            timeout=120,
        )
        result = response.json()
        trace.append(f"Uploaded sanitized dataset: {result.get('dataset_id')}")

        return {
            "pii_detected": True,
            "pii_columns": pii_cols,
            "reasons": reasons,
            "columns_removed": pii_cols,
            "dataset_url": result.get("dataset_url", ""),
            "dataset_id": result.get("dataset_id", ""),
            "summary": f"Sanitized: removed {len(pii_cols)} PII columns ({', '.join(pii_cols)})",
            "trace": trace,
        }
