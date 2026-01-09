"""Agent State Definition"""
from typing import List, Dict, Any, Optional, TypedDict, Union, Annotated
import operator

class PlanStep(TypedDict):
    step_id: int
    tool_name: str
    tool_args: Dict[str, Any]
    description: str
    status: str # "pending", "success", "failed"
    result: Optional[str] = None

class AgentState(TypedDict):
    # Inputs
    input: str  # User query
    thread_id: Optional[str]  # Conversation thread ID
    chat_history: List[Dict[str, str]]  # Context from previous messages
    uploaded_dataset_ids: List[str]  # Dataset IDs from frontend (can be empty)

    # Planning
    plan: List[PlanStep]
    current_step_index: int

    # Execution Memory
    # specific logical pointers for datasets, e.g. "source_data" -> "uuid-123"
    dataset_map: Dict[str, str]

    # Global Configuration (Model params, preferences)
    run_config: Dict[str, Any]

    # Scratchpad for tool outputs/thoughts
    scratchpad: Annotated[List[str], operator.add]

    # Final Output
    response: Optional[str]

    # Error tracking
    error: Optional[str]
