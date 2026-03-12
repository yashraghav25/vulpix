"""Agent State Definition - Clean and Robust"""
from typing import List, Dict, Any, Optional, TypedDict, Annotated, Union
from datetime import datetime
import operator
import logging
import io

import pandas as pd
import requests

from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)


class DatasetInfo(TypedDict):
    """Dataset with ID, URL, and rich metadata"""
    id: str
    url: str
    name: str
    description: str
    source_tool: Optional[str]
    row_count: Optional[int]
    column_count: Optional[int]
    columns: Optional[List[str]]
    preview: Optional[List[Dict[str, Any]]]
    summary: Optional[str]
    tags: Optional[List[str]]
    parent_id: Optional[str]
    embedding_id: Optional[str]
    trusted: bool
    created_at: str


class ArtifactInfo(TypedDict):
    """Artifact with ID, URL, and metadata"""
    id: str
    url: str
    type: str
    filename: str
    name: str
    description: str
    source_tool: str
    parameters_used: Dict[str, Any]
    metadata: Optional[Dict[str, Any]]
    created_at: str


class WorkflowStep(TypedDict):
    """Workflow step for frontend display"""
    step_id: int
    tool_name: str
    status: str  # pending, running, completed, failed
    title: str
    input_summary: str
    output_summary: Optional[str]
    dataset_produced: Optional[str]
    artifact_produced: Optional[str]
    metrics: Optional[Dict[str, Any]]
    trace: Optional[List[str]]
    timestamp: str


class PlanStep(TypedDict):
    """Individual step in execution plan"""
    step_id: int
    tool_name: str
    tool_args: Dict[str, Any]
    description: str
    status: str  # pending, success, failed
    result: Optional[str]


class AgentState(TypedDict):
    # Inputs
    input: str
    thread_id: Optional[str]
    user_id: Optional[str]
    chat_history: List[Dict[str, str]]

    # Data tracking
    datasets: Dict[str, DatasetInfo]
    artifacts: Dict[str, ArtifactInfo]

    # Workflow
    workflow_steps: List[WorkflowStep]

    # Planning
    plan: List[PlanStep]
    current_step_index: int

    # Execution
    run_config: Dict[str, Any]
    scratchpad: Annotated[List[str], operator.add]

    # Output
    response: Optional[str]
    error: Optional[str]


# --- Robust Summary Helpers (No LLM, fail-safe) ---

def summarize_datasets_for_llm(datasets: Dict[str, DatasetInfo]) -> str:
    """
    Create concise summary of datasets for LLM context.
    Robust: handles missing fields, never throws.
    """
    if not datasets:
        return "No datasets available."
    
    lines = []
    for key, ds in datasets.items():
        try:
            name = _safe_get(ds, 'name', key)
            desc = _safe_get(ds, 'description', 'Dataset')
            rows = _safe_get(ds, 'row_count', '?')
            cols = _safe_get(ds, 'column_count', '?')
            source = _safe_get(ds, 'source_tool', '')
            
            url = _safe_get(ds, 'url', '')
            
            line = f"- {name}: {desc}"
            if url:
                line += f" (URL: {url})"
            if rows != '?' or cols != '?':
                line += f" ({rows} rows, {cols} columns)"
            if source:
                line += f" [from: {source}]"
            lines.append(line)
        except Exception as e:
            logger.warning(f"Failed to summarize dataset '{key}': {e}")
            lines.append(f"- {key}: (metadata unavailable)")
    
    return "\n".join(lines)


def truncate_datasets_summary(summary: str, max_chars: int = 4000) -> str:
    """
    Truncate dataset summary to prevent token overflow in LLM prompts.
    If summary exceeds max_chars, keep first portion and append truncation notice.
    """
    if not summary or len(summary) <= max_chars:
        return summary

    # Split by dataset entries and keep as many as fit
    lines = summary.split("\n")
    kept = []
    char_count = 0
    truncated_count = 0

    for line in lines:
        if char_count + len(line) + 1 > max_chars - 100:  # Reserve space for notice
            truncated_count += 1
            continue
        kept.append(line)
        char_count += len(line) + 1

    if truncated_count > 0:
        kept.append(f"\n... and {truncated_count} more dataset entries (truncated to save context)")

    return "\n".join(kept)


def summarize_artifacts_for_llm(artifacts: Dict[str, ArtifactInfo]) -> str:
    """
    Create concise summary of artifacts for LLM context.
    Robust: handles missing fields, never throws.
    """
    if not artifacts:
        return "No artifacts created."
    
    lines = []
    for key, art in artifacts.items():
        try:
            name = _safe_get(art, 'name', key)
            art_type = _safe_get(art, 'type', 'unknown')
            desc = _safe_get(art, 'description', '')
            source = _safe_get(art, 'source_tool', '')
            
            line = f"- {name} ({art_type})"
            if desc:
                line += f": {desc}"
            if source:
                line += f" [from: {source}]"
            
            # Add key parameters if available
            params = _safe_get(art, 'parameters_used', {})
            if params and isinstance(params, dict):
                # Only show important params
                important_keys = ['strategy', 'model_type', 'epochs', 'target_column']
                shown_params = {k: v for k, v in params.items() if k in important_keys}
                if shown_params:
                    params_str = ", ".join(f"{k}={v}" for k, v in shown_params.items())
                    line += f" [{params_str}]"
            
            lines.append(line)
        except Exception as e:
            logger.warning(f"Failed to summarize artifact '{key}': {e}")
            lines.append(f"- {key}: (metadata unavailable)")
    
    return "\n".join(lines)


def get_dataset_preview(datasets: Dict[str, 'DatasetInfo'], max_rows: int = 20) -> str:
    """
    Fetch and format first N rows of datasets for LLM context.
    Returns a formatted string with column names and sample data.
    
    Args:
        datasets: Dictionary of dataset info with URLs
        max_rows: Maximum rows to preview (default 20)
    
    Returns:
        Formatted string with dataset previews
    """
    if not datasets:
        return "No datasets to preview."
    
    previews = []
    
    for key, ds in datasets.items():
        try:
            url = ds.get('url', '')
            name = ds.get('name', key)
            
            if not url:
                previews.append(f"### {name}\nNo URL available for preview.")
                continue
            
            # Fetch data from URL
            try:
                # Sanitize URL: handle common "generated URL ends with dot" issue
                url = url.strip().rstrip('.')
                
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                content = response.content
            except requests.RequestException as e:
                logger.warning(f"Failed to fetch dataset '{key}' from URL: {url} | Error: {e}")
                previews.append(f"### {name}\nCould not fetch data (network error).")
                continue
            
            # Try to parse using universal loader
            df = None
            if content:
                try:
                    df = load_dataframe_from_content(content, url, nrows=max_rows)
                except Exception as e:
                    logger.warning(f"Failed to parse dataset '{key}': {e}")
                    previews.append(f"### {name}\nCould not parse data format.")
                    continue
            
            if df is not None and not df.empty:
                # Format column info
                columns_info = ", ".join([f"{col} ({df[col].dtype})" for col in df.columns])
                
                # Format data as markdown table (hash strings to prevent PII leak)
                def sanitize_value(val, dtype):
                    import pandas as pd
                    import hashlib
                    if pd.isna(val):
                        return "NaN"
                    if pd.api.types.is_numeric_dtype(dtype) or pd.api.types.is_bool_dtype(dtype):
                        s = str(val)
                        return s[:27] + "..." if len(s) > 30 else s
                    else:
                        s = str(val)
                        if len(s.strip()) == 0:
                            return "Empty"
                        # Hash strings consistently so LLM can recognize cardinality (repeated categories) 
                        return "Hash_" + hashlib.md5(s.encode('utf-8')).hexdigest()[:8]
                
                # Create header
                table_lines = []
                headers = list(df.columns)
                table_lines.append("| " + " | ".join(headers) + " |")
                table_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                
                # Create rows
                for _, row in df.iterrows():
                    row_values = [sanitize_value(row[col], df[col].dtype) for col in headers]
                    table_lines.append("| " + " | ".join(row_values) + " |")
                
                preview_text = f"""### {name}
**Columns ({len(df.columns)}):** {columns_info}
**Rows shown:** {len(df)} (first {max_rows} rows)

{chr(10).join(table_lines)}"""
                previews.append(preview_text)
            else:
                previews.append(f"### {name}\nDataset is empty.")
                
        except Exception as e:
            logger.warning(f"Failed to preview dataset '{key}': {e}")
            previews.append(f"### {key}\nPreview unavailable: {str(e)}")
    
    return "\n\n".join(previews) if previews else "No dataset previews available."


def summarize_scratchpad(scratchpad: List[str], limit: int = 5) -> str:
    """
    Create summary of recent scratchpad entries.
    Robust: handles edge cases.
    """
    if not scratchpad:
        return "No previous activity."
    
    try:
        recent = scratchpad[-limit:] if len(scratchpad) > limit else scratchpad
        return "\n".join(str(entry) for entry in recent)
    except Exception as e:
        logger.warning(f"Failed to summarize scratchpad: {e}")
        return "Activity log unavailable."


def _safe_get(d: Dict, key: str, default: Any = None) -> Any:
    """Safely get a value from dict, handling None and missing keys."""
    try:
        value = d.get(key)
        return value if value is not None else default
    except:
        return default


def create_workflow_step(
    step_id: int,
    tool_name: str,
    status: str,
    description: str,
    output_summary: Optional[str] = None,
    dataset_key: Optional[str] = None,
    artifact_key: Optional[str] = None,
    metrics: Optional[Dict] = None,
    trace: Optional[List[str]] = None
) -> WorkflowStep:
    """
    Factory function to create a WorkflowStep with defaults.
    Robust: handles missing data gracefully.
    """
    return {
        "step_id": step_id,
        "tool_name": tool_name,
        "status": status,
        "title": tool_name.replace("_", " ").title(),
        "input_summary": description or f"Execute {tool_name}",
        "output_summary": output_summary,
        "dataset_produced": dataset_key,
        "artifact_produced": artifact_key,
        "metrics": metrics,
        "trace": trace,
        "timestamp": datetime.utcnow().isoformat()
    }


def create_dataset_info(
    dataset_id: str,
    url: str,
    tool_name: str,
    description: str = "",
    row_count: Optional[int] = None,
    column_count: Optional[int] = None,
    name: Optional[str] = None,
    columns: Optional[List[str]] = None,
    preview: Optional[List[Dict[str, Any]]] = None,
    summary: Optional[str] = None,
    tags: Optional[List[str]] = None,
    parent_id: Optional[str] = None,
    embedding_id: Optional[str] = None,
    trusted: bool = True
) -> DatasetInfo:
    """
    Factory function to create a DatasetInfo with defaults and metadata.
    """
    return {
        "id": dataset_id,
        "url": url,
        "name": name or f"{tool_name.replace('_', ' ').title()} Output",
        "description": description or f"Generated by {tool_name}",
        "source_tool": tool_name,
        "row_count": row_count,
        "column_count": column_count,
        "columns": columns,
        "preview": preview,
        "summary": summary,
        "tags": tags,
        "parent_id": parent_id,
        "embedding_id": embedding_id,
        "trusted": trusted,
        "created_at": datetime.utcnow().isoformat()
    }

# --- Metadata Enrichment ---
def enrich_dataset_metadata(df: pd.DataFrame, filename: str) -> Dict[str, Any]:
    """
    Extracts rich metadata from a DataFrame for the Dataset Registry.
    Provides columns, summary, auto-tags, and secure hashed preview.
    """
    import hashlib
    
    # 1. Columns
    columns = list(df.columns)
    
    # 2. Hashed Preview (top 3 rows)
    # Never store raw data in state to prevent PII leakage
    preview = []
    for _, row in df.head(3).iterrows():
        safe_row = {}
        for col in columns:
            val = row[col]
            if pd.isna(val):
                safe_row[col] = "NaN"
            elif pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col]):
                safe_row[col] = val # Numbers/bools are generally safe
            else:
                s = str(val)
                if len(s.strip()) == 0:
                    safe_row[col] = "Empty"
                else:
                    safe_row[col] = "Hash_" + hashlib.md5(s.encode('utf-8')).hexdigest()[:8]
        preview.append(safe_row)
        
    # 3. Simple Summary
    num_cols = len(df.select_dtypes(include=['number']).columns)
    cat_cols = len(columns) - num_cols
    summary_parts = [
        f"Data with {len(df)} rows and {len(columns)} columns",
        f"({num_cols} numeric, {cat_cols} categorical)."
    ]
    summary = " ".join(summary_parts)
    
    # 4. Auto-tags based on filename and column names
    tags = set()
    name_lower = filename.lower()
    if 'heart' in name_lower or 'cardio' in name_lower: tags.add('health')
    if 'bank' in name_lower or 'finance' in name_lower: tags.add('finance')
    if 'time' in name_lower or 'date' in name_lower: tags.add('timeseries')
    
    col_str = " ".join(columns).lower()
    if 'age' in col_str or 'gender' in col_str: tags.add('demographics')
    if 'price' in col_str or 'cost' in col_str or 'salary' in col_str: tags.add('monetary')
    if 'date' in col_str or 'timestamp' in col_str: tags.add('timeseries')
    
    if len(df) > 100000: tags.add('large')
    elif len(df) < 1000: tags.add('small')
    
    return {
        "columns": columns,
        "preview": preview,
        "summary": summary,
        "tags": list(tags)
    }

def compute_dataset_embedding(metadata: Dict[str, Any], filename: str) -> Optional[List[float]]:
    """
    Computes an embedding vector for the dataset's metadata to allow semantic resolution.
    Only embeds safe metadata, never raw PII.
    """
    import os
    try:
        # Build text representation (filename + columns + summary + tags)
        text_parts = [
            f"Filename: {filename}",
            f"Summary: {metadata.get('summary', '')}"
        ]
        
        cols = metadata.get('columns', [])
        if cols:
            text_parts.append(f"Columns: {', '.join(cols)}")
            
        tags = metadata.get('tags', [])
        if tags:
            text_parts.append(f"Tags: {', '.join(tags)}")
            
        embed_text = " | ".join(text_parts)
        
        # Try OpenAI embeddings
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            from langchain_openai import OpenAIEmbeddings
            embeddings = OpenAIEmbeddings(openai_api_key=openai_key)
            return embeddings.embed_query(embed_text)
            
        # Try Gemini embeddings fallback
        gemini_key = os.getenv("GEMINI_API_KEY")
        if gemini_key:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
            embeddings = GoogleGenerativeAIEmbeddings(google_api_key=gemini_key, model="models/embedding-001")
            return embeddings.embed_query(embed_text)
            
        logger.warning("No API key found for embeddings. Semantic dataset resolution will degrade to fuzzy matching.")
        return None
        
    except Exception as e:
        logger.error(f"Failed to compute dataset metadata embedding: {e}")
        return None


def create_artifact_info(
    artifact_id: str,
    url: str,
    tool_name: str,
    artifact_type: str,
    filename: str,
    description: str = "",
    parameters: Optional[Dict] = None,
    metadata: Optional[Dict] = None
) -> ArtifactInfo:
    """
    Factory function to create an ArtifactInfo with defaults.
    """
    return {
        "id": artifact_id,
        "url": url,
        "type": artifact_type,
        "filename": filename,
        "name": f"{tool_name.replace('_', ' ').title()} Result",
        "description": description or f"Created by {tool_name}",
        "source_tool": tool_name,
        "parameters_used": parameters or {},
        "metadata": metadata or {},
        "created_at": datetime.utcnow().isoformat()
    }
