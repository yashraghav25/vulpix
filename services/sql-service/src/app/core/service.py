"""Core SQL Service Logic — migrated from VulChat modules/sql/logic.py"""
import os
import io
import logging
import requests
import pandas as pd
import duckdb
from typing import Dict, Any

logger = logging.getLogger(__name__)
from common.data_utils import load_dataframe_from_content



DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


# =============================================================================
# LLM HELPER — Vulpix pattern (Gemini first, OpenAI fallback)
# =============================================================================

def get_llm():
    """Get LLM for NL-to-SQL translation."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0)

    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(
                model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0
            )
        except ImportError:
            pass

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
        return load_dataframe_from_content(resp.content, dataset_url)
    except Exception as e:
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# QUERY VALIDATION & SAFEGUARDS
# =============================================================================

DANGEROUS_KEYWORDS = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE", "COPY", "IMPORT"]

def _validate_and_wrap_query(query: str) -> tuple[str, list]:
    """Validate query for risky patterns and wrap with limits & safety checks."""
    upper = query.upper()
    warnings = []
    
    # 1. Block dangerous keywords
    for kw in DANGEROUS_KEYWORDS:
        if kw in upper:
            logger.warning(f"Blocked dangerous SQL keyword: {kw}")
            warnings.append(f"CRITICAL: Blocked dangerous keyword '{kw}'")
            return "SELECT * FROM data LIMIT 10", warnings

    # 2. Detect Cartesian Explosions (CROSS JOIN)
    if "CROSS JOIN" in upper:
        warnings.append("WARNING: CROSS JOIN detected. This may cause an exponential row explosion.")
    elif " JOIN " in upper and " ON " not in upper:
        warnings.append("WARNING: JOIN without ON clause detected. This behaves like a CROSS JOIN.")

    # 3. Detect unsafe aggregates
    aggs = ["SUM(", "AVG(", "COUNT(", "MAX(", "MIN("]
    has_agg = any(agg in upper for agg in aggs)
    if has_agg and "GROUP BY" not in upper:
        warnings.append("NOTE: Aggregation detected without GROUP BY. Confirm this global aggregate behavior.")

    # 4. Wrap with LIMIT automatically if missing
    if "LIMIT " not in upper:
        query = f"SELECT * FROM ({query}) LIMIT 5000"
        warnings.append("SAFETY: Automatically wrapped query with LIMIT 5000 to prevent runaway execution.")
        
    return query, warnings


# =============================================================================
# TOOL AGENT — translates NL to SQL
# =============================================================================

def _generate_sql(df: pd.DataFrame, user_specification: str) -> Dict[str, Any]:
    """Use LLM to generate SQL query from natural language."""
    llm = get_llm()

    col_info = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        # Pre-query Data Profiling
        null_pct = df[col].isna().mean() * 100
        unique_cnt = df[col].nunique()
        sample = df[col].dropna().head(3).tolist()
        col_info.append(f"  - {col} ({dtype}): nulls={null_pct:.1f}%, unique_vals={unique_cnt}, sample={sample}")

    prompt = f"""Based on the dataset schema and user's request, generate a SQL query.

Table name: "data"
Total Rows: {len(df)}
Columns Profiling:
{chr(10).join(col_info)}

User Request: {user_specification}

Rules:
- Use table name "data"
- Only use columns that exist above. BEWARE of nulls! Use COALESCE or conditional logic if aggregating high-null columns.
- No DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE.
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
        raw_query = decision["sql_query"]
        trace.append(f"LLM Reasoned: {decision.get('reasoning', 'N/A')}")
        
        # 3. Validate & Wrap Query
        sql_query, warnings = _validate_and_wrap_query(raw_query)
        trace.append(f"Validated SQL: {sql_query}")
        
        if warnings:
            trace.extend(warnings)

        # 4. Execute with DuckDB & Hard Limits
        try:
            conn = duckdb.connect()
            # Security limits
            conn.execute("SET enable_external_access=false")
            # Enforce 1GB Memory Limit
            conn.execute("PRAGMA memory_limit='1GB'")
            # Limit Threads to prevent CPU starvation
            conn.execute("PRAGMA threads=2")
            
            conn.register("data", df)
            
            input_row_count = len(df)
            result_df = conn.execute(sql_query).fetchdf()
            conn.close()

            # 5. Post-Query Sanity Checks
            output_row_count = len(result_df)
            trace.append(f"Query executed successfully, returning {output_row_count} rows.")
            
            if output_row_count > input_row_count * 2 and input_row_count > 100:
                warning_msg = f"CRITICAL: Row Explosion Detected! Input was {input_row_count} rows, output is {output_row_count}. Check for invalid JOINs."
                trace.append(warning_msg)
                warnings.append(warning_msg)
                
            null_outputs = result_df.isna().sum().sum()
            if null_outputs > 0:
                warnings.append(f"NOTE: Result contains {null_outputs} NULL values. Ensure aggregations didn't silently drop math on these.")

            # 6. Upload result dataset to Data Service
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

            
            summary_str = f"Executed: {sql_query}"
            if warnings:
                summary_str += f" | {len(warnings)} Warnings Generated (See trace)"

            return {
                "summary": summary_str,
                "columns": list(result_df.columns),
                "rows": result_df.head(100).to_dict("records"),
                "row_count": output_row_count,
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
