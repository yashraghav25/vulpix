"""Core SQL Service Logic — migrated from VulChat modules/sql/logic.py"""
import os
import io
import logging
import requests
import pandas as pd
import duckdb
from typing import Dict, Any

logger = logging.getLogger(__name__)


DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


# =============================================================================
# LLM HELPER — Vulpix pattern (Gemini first, OpenAI fallback)
# =============================================================================

def get_llm():
    """Get LLM for NL-to-SQL translation."""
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
        return pd.read_csv(io.BytesIO(resp.content))
    except Exception as e:
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# DANGEROUS KEYWORD CHECK
# =============================================================================

DANGEROUS_KEYWORDS = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE"]


def _sanitize_query(query: str) -> str:
    """Block dangerous SQL operations."""
    upper = query.upper()
    for kw in DANGEROUS_KEYWORDS:
        if kw in upper:
            logger.warning(f"Blocked dangerous SQL keyword: {kw}")
            return "SELECT * FROM data LIMIT 10"
    return query


# =============================================================================
# TOOL AGENT — translates NL to SQL
# =============================================================================

def _generate_sql(df: pd.DataFrame, user_specification: str) -> Dict[str, Any]:
    """Use LLM to generate SQL query from natural language."""
    llm = get_llm()

    col_info = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        sample = df[col].dropna().head(3).tolist()
        col_info.append(f"  - {col} ({dtype}): sample {sample}")

    prompt = f"""Based on the dataset schema and user's request, generate a SQL query.

Table name: "data"
Columns:
{chr(10).join(col_info)}
Rows: {len(df)}

User Request: {user_specification}

Rules:
- Use table name "data"
- Only use columns that exist above
- No DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE
- If user asks for "all" or "overview", use LIMIT 10
- For aggregations, use GROUP BY

Return ONLY a JSON object:
{{"sql_query": "SELECT ...", "reasoning": "...", "estimated_rows": 10}}
"""

    if llm:
        try:
            from langchain_core.output_parsers import JsonOutputParser
            parser = JsonOutputParser()
            result = (llm | parser).invoke(prompt)
            if "sql_query" in result:
                result["sql_query"] = _sanitize_query(result["sql_query"])
                return result
        except Exception as e:
            logger.warning(f"LLM SQL generation failed: {e}, using fallback")

    # Fallback
    spec_lower = user_specification.lower()
    if "count" in spec_lower:
        query = "SELECT COUNT(*) as count FROM data"
    elif "sort" in spec_lower or "order" in spec_lower:
        query = "SELECT * FROM data ORDER BY 1 LIMIT 10"
    else:
        query = "SELECT * FROM data LIMIT 10"

    return {"sql_query": query, "reasoning": "Fallback rule-based query", "estimated_rows": 10}


# =============================================================================
# MAIN SERVICE CLASS
# =============================================================================

class SQLService:
    """SQL Service — translates NL to SQL, executes on DuckDB, returns results."""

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

    def query(self, dataset_url: str, user_id: str, user_specification: str) -> Dict[str, Any]:
        trace = []

        # 1. Download
        df = _download_dataset(dataset_url)
        trace.append(f"Downloaded dataset: {len(df)} rows × {len(df.columns)} cols")

        # 2. Generate SQL
        decision = _generate_sql(df, user_specification)
        sql_query = decision["sql_query"]
        trace.append(f"Generated SQL: {sql_query}")

        # 3. Execute with DuckDB
        try:
            conn = duckdb.connect()
            conn.register("data", df)
            result_df = conn.execute(sql_query).fetchdf()
            conn.close()

            trace.append(f"Query returned {len(result_df)} rows")

            # 4. Upload result dataset to Data Service
            csv_data = result_df.to_csv(index=False)
            try:
                response = self._request_with_retry(
                    "POST",
                    f"{DATA_SERVICE_URL}/upload",
                    data={
                        "user_id": user_id,
                        "data": csv_data,
                        "filename": "sql_query_result.csv",
                    },
                    timeout=120,
                )
                upload_result = response.json()
                dataset_id = upload_result.get("dataset_id")
                dataset_url_new = upload_result.get("dataset_url")
                trace.append(f"Uploaded SQL result: {dataset_id}")
            except Exception as e:
                trace.append(f"Failed to upload SQL result: {e}")
                dataset_id = None
                dataset_url_new = None

            return {
                "summary": f"Executed: {sql_query}",
                "columns": list(result_df.columns),
                "rows": result_df.head(100).to_dict("records"),
                "row_count": len(result_df),
                "query_executed": sql_query,
                "dataset_id": dataset_id,
                "dataset_url": dataset_url_new,
                "trace": trace,
            }
        except Exception as e:
            trace.append(f"Query error: {e}")
            return {
                "summary": f"Query failed: {e}",
                "columns": [],
                "rows": [],
                "row_count": 0,
                "query_executed": sql_query,
                "dataset_id": None,
                "dataset_url": None,
                "trace": trace,
            }
