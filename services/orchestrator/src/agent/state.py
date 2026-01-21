"""Agent State Definition - Clean and Robust"""
from typing import List, Dict, Any, Optional, TypedDict, Annotated
from datetime import datetime
import operator
import logging

logger = logging.getLogger(__name__)


class DatasetInfo(TypedDict):
    """Dataset with ID, URL, and metadata"""
    id: str
    url: str
    name: str
    description: str
    source_tool: Optional[str]
    row_count: Optional[int]
    column_count: Optional[int]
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
    column_count: Optional[int] = None
) -> DatasetInfo:
    """
    Factory function to create a DatasetInfo with defaults.
    """
    return {
        "id": dataset_id,
        "url": url,
        "name": f"{tool_name.replace('_', ' ').title()} Output",
        "description": description or f"Generated by {tool_name}",
        "source_tool": tool_name,
        "row_count": row_count,
        "column_count": column_count,
        "created_at": datetime.utcnow().isoformat()
    }


def create_artifact_info(
    artifact_id: str,
    url: str,
    tool_name: str,
    artifact_type: str,
    filename: str,
    description: str = "",
    parameters: Optional[Dict] = None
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
        "created_at": datetime.utcnow().isoformat()
    }
