"""Pydantic models for Orchestrator API - Enhanced with Rich Metadata"""
from pydantic import BaseModel
from typing import Optional, Dict, List, Any


class DatasetInfo(BaseModel):
    """Dataset with ID, URL, and rich metadata"""
    id: str
    url: str
    name: str
    description: str
    source_tool: Optional[str] = None
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    columns: Optional[List[str]] = None
    preview: Optional[List[Dict[str, Any]]] = None
    summary: Optional[str] = None
    tags: Optional[List[str]] = None
    parent_id: Optional[str] = None
    embedding_id: Optional[str] = None
    trusted: bool = True
    created_at: str


class ArtifactInfo(BaseModel):
    """Artifact with ID, URL, and rich metadata"""
    id: str
    url: str
    type: str
    filename: str
    name: str
    description: str
    source_tool: str
    parameters_used: Dict[str, Any] = {}
    metadata: Optional[Dict[str, Any]] = None  # Added: timestamp, thread_id
    created_at: str


class WorkflowStep(BaseModel):
    """Workflow step for frontend display - conversational and informative"""
    step_id: int
    tool_name: str
    status: str
    title: str
    input_summary: str
    output_summary: Optional[str] = None
    dataset_produced: Optional[str] = None
    artifact_produced: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None
    timestamp: str


class AgentRequest(BaseModel):
    """Request to chat endpoint"""
    input: str  # User's message
    thread_id: Optional[str] = None  # For conversation continuity
    user_id: Optional[str] = None  # For GCS paths
    # Frontend sends dataset info after upload
    dataset_url: Optional[str] = None
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None  # User-provided name


class AgentResponse(BaseModel):
    """Response from chat endpoint - rich with metadata"""
    response: str
    thread_id: str
    # All datasets with rich metadata
    datasets: Dict[str, DatasetInfo] = {}
    # All artifacts with rich metadata
    artifacts: Dict[str, ArtifactInfo] = {}
    # Workflow timeline for frontend
    workflow_steps: List[WorkflowStep] = []
    # Raw plan (for debugging/advanced users)
    plan: Optional[List[Dict]] = None
