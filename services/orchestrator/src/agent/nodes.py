"""Agent Nodes: Planner, Executor, Responder"""
import os
import json
import logging
from typing import Dict, Any, List

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

from .state import AgentState, PlanStep
from .tools import TOOL_REGISTRY

logger = logging.getLogger(__name__)

# --- Planner Logic ---

PLANNER_SYSTEM_PROMPT = """
You are the Planner for a Data Copilot system.
Your goal is to understand the user's data request and create a step-by-step Execution Plan.

Available Tools:
{tool_descriptions}

Current System State:
- Known Datasets (Metadata): {dataset_map}
- Available Dataset IDs: {uploaded_dataset_ids}
- Execution History: {scratchpad}

IMPORTANT: NEW ARCHITECTURE RULES
1. Do NOT specify hyperparameters (epochs, batch_size, model_type) in tool_args.
2. Instead, provide ONLY:
   - dataset_id: The dataset to operate on
   - user_specification: Natural language description of what user wants
   Example: {{"dataset_id": "ds-123", "user_specification": "Generate 10k synthetic rows using best model"}}
3. Tool agents will automatically analyze datasets and decide optimal hyperparameters.

Rules:
1. Break down the request into logical steps.
2. Use ONLY the available tools.
3. ARGUMENT SELECTION:
   - Provide dataset_id from available datasets or dataset_map
   - Provide user_specification: Natural language description extracted from user request
   - DO NOT include: epochs, batch_size, model_type, strategy (tool agents decide these)
4. Output strict JSON format with a 'steps' list.
5. Each step matches the 'PlanStep' structure: {{ "step_id": 1, "tool_name": "...", "tool_args": {{"dataset_id": "...", "user_specification": "..."}}, "description": "..." }}

Current User Request: {input}
Context/Chat History: {chat_history}
"""

def get_llm():
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("API Key not found")
    return ChatGoogleGenerativeAI(model="gemini-pro", google_api_key=api_key, temperature=0)

def planner_node(state: AgentState) -> Dict[str, Any]:
    """
    Refines or Generates a plan.
    """
    logger.info("--- Planner Node ---")

    # Format tool descriptions
    tool_desc_str = ""
    for tool in TOOL_REGISTRY:
        tool_desc_str += f"- {tool['name']}: {tool['description']}\n"

    prompt = ChatPromptTemplate.from_messages([
        ("system", PLANNER_SYSTEM_PROMPT),
        ("human", "{input}")
    ])

    chain = prompt | get_llm() | JsonOutputParser()

    try:
        response = chain.invoke({
            "tool_descriptions": tool_desc_str,
            "input": state["input"],
            "chat_history": str(state.get("chat_history", [])),
            "dataset_map": str(state.get("dataset_map", {})),
            "uploaded_dataset_ids": str(state.get("uploaded_dataset_ids", [])),
            "scratchpad": str(state.get("scratchpad", []))
        })

        # Validating response structure (basic)
        steps = response.get("steps", [])

        # Normalize steps
        final_steps = []
        for i, s in enumerate(steps):
            final_steps.append({
                "step_id": i + 1,
                "tool_name": s["tool_name"],
                "tool_args": s.get("tool_args", {}),
                "description": s.get("description", ""),
                "status": "pending",
                "result": None
            })

        return {"plan": final_steps, "current_step_index": 0, "error": None}

    except Exception as e:
        logger.error(f"Planning failed: {e}")
        return {"error": f"Planning failed: {str(e)}", "response": "Sorry, I couldn't create a plan for that request."}

# --- Executor Logic ---

def tool_executor_node(state: AgentState) -> Dict[str, Any]:
    """
    Executes the current step in the plan.
    """
    idx = state["current_step_index"]
    plan = state["plan"]

    if idx >= len(plan):
        return {} # Done

    step = plan[idx]
    logger.info(f"--- Executing Step {idx+1}: {step['tool_name']} ---")

    tool_name = step["tool_name"]
    tool_args = step["tool_args"]

    # Resolve logical dataset references in args
    # e.g. if arg is "PREVIOUS_RESULT", replace with actual ID from dataset_map or scratchpad
    # This is a simplified resolution strategy
    for k, v in tool_args.items():
        if isinstance(v, str) and v in state.get("dataset_map", {}):
            tool_args[k] = state["dataset_map"][v]

    # Find tool function
    tool_func = None
    for tool in TOOL_REGISTRY:
        if tool["name"] == tool_name:
            tool_func = tool["func"]
            break

    if not tool_func:
        logger.error(f"Tool {tool_name} not found")
        step["status"] = "failed"
        step["result"] = f"Tool {tool_name} not found"
        return {"plan": plan, "error": f"Tool {tool_name} not found"}

    # Merge Global Configs (run_config) into tool_args if keys missing
    # This allows the user to set "epochs=50" once and have it apply to all training steps
    run_config = state.get("run_config", {})
    if run_config:
        for k, v in run_config.items():
            if k not in tool_args:
                # Only apply if the tool actually accepts this arg (naive check via Tool Registry sig would be better)
                # For now, we apply if the key is a known config param
                if k in ["epochs", "batch_size", "model_type", "strategy"]:
                    tool_args[k] = v

    # Execute
    try:
        # Inspect tool signature to filter args
        import inspect
        sig = inspect.signature(tool_func)
        valid_params = set(sig.parameters.keys())

        # Filter tool_args to only include valid parameters
        filtered_args = {k: v for k, v in tool_args.items() if k in valid_params}

        # If the tool accepts **kwargs, pass everything
        has_kwargs = any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values())
        if has_kwargs:
            filtered_args = tool_args

        # Clean tool_args: Remove keys where value is None or "NaN" strings
        # This allows defaults to kick in
        cleaned_args = {}
        for k, v in filtered_args.items():
            if v is None:
                continue
            if isinstance(v, str) and v.lower() == "nan":
                continue
            cleaned_args[k] = v

        result = tool_func(**cleaned_args)
        step["status"] = "success"
        step["result"] = str(result)

        # Parse Result to update dataset_map with relevant info (IDs)
        import re
        new_dataset_map = state.get("dataset_map", {}).copy()

        # Regex to find "ID: <something>" or "Dataset ID: <something>"
        # Most tools return "ID: <uuid>"
        id_match = re.search(r"(?:ID|Dataset ID):?\s*([a-zA-Z0-9_\-]+)", str(result))
        if id_match:
            found_id = id_match.group(1)
            # Use tool name + step index as key, or try to guess a better name
            # e.g. "step1_ingest_output" -> "123..."
            key_name = f"step_{idx+1}_{tool_name}_output"
            new_dataset_map[key_name] = found_id

        # Also append to scratchpad (Execution History)
        new_scratchpad = state.get("scratchpad", []) + [f"Step {idx+1} ({tool_name}): {result}"]

        return {
            "plan": plan,
            "current_step_index": idx + 1,
            "scratchpad": new_scratchpad,
            "dataset_map": new_dataset_map
        }

    except TypeError as e:
         # Handle arg mismatch
        logger.error(f"Tool Argument Mismatch: {e}")
        step["status"] = "failed"
        step["result"] = f"Argument Error: {str(e)}"
        return {"plan": plan, "error": f"Argument Error: {str(e)}"}

    except Exception as e:
        logger.error(f"Tool execution failed: {e}")
        step["status"] = "failed"
        step["result"] = str(e)
        return {"plan": plan, "error": str(e)}

# --- Responder Logic ---

def responder_node(state: AgentState) -> Dict[str, Any]:
    """
    Generates final response based on execution history.
    """
    logger.info("--- Responder Node ---")

    prompt_text = f"""
    User Request: {state['input']}

    Execution History:
    {state['scratchpad']}

    Please provide a helpful summary of what was done and any results.
    """

    llm = get_llm()
    resp = llm.invoke(prompt_text)

    return {"response": resp.content}
