"""Agent Nodes: Planner, Executor, Responder - Robust and Professional"""
import os
import re
import logging
from typing import Dict, Any, List
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

from .state import (
    AgentState, PlanStep,
    summarize_datasets_for_llm,
    summarize_artifacts_for_llm,
    summarize_scratchpad,
    create_workflow_step,
    create_dataset_info,
    create_artifact_info
)
from .tools import TOOL_REGISTRY

logger = logging.getLogger(__name__)


# --- Planner System Prompt ---

PLANNER_SYSTEM_PROMPT = """
You are the Data Copilot Planner. You help users transform, analyze, and enhance their data through a series of tools.

## Your Role
Analyze the user's request and create a step-by-step execution plan using available tools.

## Available Tools
{tool_descriptions}

## Current Context

**User's Datasets:**
{datasets_summary}

**Artifacts Created:**
{artifacts_summary}

**User ID:** {user_id}

**Recent Activity:**
{scratchpad_summary}

## Planning Guidelines

1. **Understand Intent**: Determine what the user wants to achieve.
2. **Extract Parameters**: Infer from the user's message:
   - Target column: Look for "target", "label", "predict", or column names
   - Strategy preferences: "quick", "best quality", "SMOTE", etc.
   - Counts/numbers: rows to generate, sample sizes
3. **Chain Steps**: Output of one step can feed into the next.
4. **Be Efficient**: Include only necessary steps.

## Output Format

Return JSON with a "steps" array:
```json
{{
  "steps": [
    {{
      "tool_name": "balance_dataset",
      "tool_args": {{
        "dataset_url": "input",
        "user_id": "{user_id}",
        "user_specification": "Balance the target column using appropriate strategy"
      }},
      "description": "Balance dataset to address class imbalance"
    }}
  ]
}}
```

For `dataset_url`, use the logical key (e.g., "input", "step_1_balance_dataset"). It will be resolved to the actual URL.

## User Request
{input}
"""


def get_llm():
    """Get LLM instance for planning and response generation."""
    import os
    # Try OpenAI first
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        return ChatOpenAI(model="gpt-4o", openai_api_key=openai_key, temperature=0.1)
    
    # Try Gemini
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-1.5-pro", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            raise ValueError("langchain-google-genai not installed")
    
    raise ValueError("OPENAI_API_KEY or GEMINI_API_KEY required")


def planner_node(state: AgentState) -> Dict[str, Any]:
    """
    Generate execution plan from user input.
    Robust: gracefully handles failures.
    """
    logger.info("Planner: Starting")

    try:
        # Build tool descriptions
        tool_lines = [f"- {t['name']}: {t['description']}" for t in TOOL_REGISTRY]
        tool_desc_str = "\n".join(tool_lines)

        # Get summaries (fail-safe functions)
        datasets_summary = summarize_datasets_for_llm(state.get("datasets", {}))
        artifacts_summary = summarize_artifacts_for_llm(state.get("artifacts", {}))
        scratchpad_summary = summarize_scratchpad(state.get("scratchpad", []), limit=3)

        prompt = ChatPromptTemplate.from_messages([
            ("system", PLANNER_SYSTEM_PROMPT),
            ("human", "Create an execution plan.")
        ])

        chain = prompt | get_llm() | JsonOutputParser()

        response = chain.invoke({
            "tool_descriptions": tool_desc_str,
            "input": state["input"],
            "datasets_summary": datasets_summary,
            "artifacts_summary": artifacts_summary,
            "user_id": state.get("user_id", "anonymous"),
            "scratchpad_summary": scratchpad_summary
        })

        steps = response.get("steps", [])
        
        if not steps:
            return {
                "response": "I understand your request but couldn't determine the appropriate actions. Could you provide more details?",
                "scratchpad": ["Planner: No actionable steps identified"],
                "error": None
            }

        # Normalize to PlanStep format
        final_steps = []
        for i, s in enumerate(steps):
            final_steps.append({
                "step_id": i + 1,
                "tool_name": s.get("tool_name", ""),
                "tool_args": s.get("tool_args", {}),
                "description": s.get("description", ""),
                "status": "pending",
                "result": None
            })

        step_names = " -> ".join([s["tool_name"] for s in final_steps])
        logger.info(f"Planner: Created {len(final_steps)} steps: {step_names}")

        return {
            "plan": final_steps,
            "current_step_index": 0,
            "scratchpad": [f"Plan created: {step_names}"],
            "error": None
        }

    except Exception as e:
        logger.error(f"Planner failed: {e}")
        return {
            "error": f"Planning error: {str(e)}",
            "response": "I encountered an issue while planning. Please try rephrasing your request.",
            "scratchpad": [f"Planner error: {str(e)[:100]}"]
        }


def tool_executor_node(state: AgentState) -> Dict[str, Any]:
    """
    Execute current plan step.
    Robust: continues on failure, logs errors.
    """
    idx = state["current_step_index"]
    plan = state["plan"]

    if idx >= len(plan):
        return {}

    step = plan[idx]
    tool_name = step["tool_name"]
    tool_args = step["tool_args"].copy()

    logger.info(f"Executor: Step {idx+1}/{len(plan)} - {tool_name}")

    # Resolve logical dataset references
    datasets = state.get("datasets", {})
    for k, v in tool_args.items():
        if isinstance(v, str) and v in datasets:
            try:
                url = datasets[v]["url"]
                # Fix: If URL is localhost (from frontend), rewrite to internal gcs host for docker
                if "localhost:4443" in url:
                    url = url.replace("localhost:4443", "gcs:4443")
                tool_args[k] = url
            except (KeyError, TypeError):
                logger.warning(f"Could not resolve dataset '{v}'")

    # Ensure user_id
    if "user_id" not in tool_args:
        tool_args["user_id"] = state.get("user_id", "anonymous")

    # Find tool
    tool_func = None
    for tool in TOOL_REGISTRY:
        if tool["name"] == tool_name:
            tool_func = tool["func"]
            break

    if not tool_func:
        error_msg = f"Tool not found: {tool_name}"
        logger.error(error_msg)
        step["status"] = "failed"
        step["result"] = error_msg
        
        # Continue to next step despite failure
        return {
            "plan": plan,
            "current_step_index": idx + 1,
            "scratchpad": [f"Step {idx+1} ({tool_name}): FAILED - {error_msg}"],
            "workflow_steps": state.get("workflow_steps", []) + [
                create_workflow_step(idx+1, tool_name, "failed", step.get("description", ""), error_msg)
            ]
        }

    # Execute tool
    try:
        import inspect
        sig = inspect.signature(tool_func)
        valid_params = set(sig.parameters.keys())
        cleaned_args = {k: v for k, v in tool_args.items() if k in valid_params and v is not None}

        result = tool_func(**cleaned_args)
        result_str = str(result)
        
        step["status"] = "success"
        step["result"] = result_str

        # Parse result for new dataset/artifact
        new_datasets = state.get("datasets", {}).copy()
        new_artifacts = state.get("artifacts", {}).copy()

        dataset_key = None
        artifact_key = None
        metrics = {}

        # Extract dataset info
        try:
            ds_id = _extract(r"Dataset ID:\s*([a-zA-Z0-9_\-]+)", result_str)
            ds_url = _extract(r"URL:\s*(https?://[^\s]+)", result_str)
            if ds_id and ds_url:
                dataset_key = f"step_{idx+1}_{tool_name}"
                new_datasets[dataset_key] = create_dataset_info(
                    dataset_id=ds_id,
                    url=ds_url,
                    tool_name=tool_name,
                    description=step.get("description", "")
                )
        except Exception as e:
            logger.debug(f"No dataset in result: {e}")

        # Extract artifact info
        try:
            art_id = _extract(r"Artifact ID:\s*([a-zA-Z0-9_\-]+)", result_str)
            art_url = _extract(r"Artifact URL:\s*(https?://[^\s]+)", result_str)
            if art_id and art_url:
                artifact_key = f"artifact_{idx+1}_{tool_name}"
                new_artifacts[artifact_key] = create_artifact_info(
                    artifact_id=art_id,
                    url=art_url,
                    tool_name=tool_name,
                    artifact_type=tool_name.split("_")[0],
                    filename=f"{tool_name}_output",
                    description=step.get("description", ""),
                    parameters=tool_args
                )
        except Exception as e:
            logger.debug(f"No artifact in result: {e}")

        # Extract metrics
        try:
            counts_str = _extract(r"Counts:\s*(\{[^}]+\})", result_str)
            if counts_str:
                import ast
                metrics["counts"] = ast.literal_eval(counts_str)
        except:
            pass

        # Extract trace (list of strings)
        trace_steps = None
        try:
            trace_str = _extract(r"Trace:\s*(\[.*?\])", result_str)
            if trace_str:
                import ast
                trace_steps = ast.literal_eval(trace_str)
        except Exception:
            pass

        # Extract summary (overrides default or extracted from specific field)
        summary_text = _extract(r"Summary:\s*(.*?)\.\s*(?:Dataset ID|Artifact ID|URL)", result_str)
        
        # Create output summary
        output_summary = summary_text if summary_text else _create_output_summary(tool_name, result_str)

        workflow_step = create_workflow_step(
            step_id=idx + 1,
            tool_name=tool_name,
            status="completed",
            description=step.get("description", ""),
            output_summary=output_summary,
            dataset_key=dataset_key,
            artifact_key=artifact_key,
            metrics=metrics if metrics else None,
            trace=trace_steps
        )

        logger.info(f"Executor: Step {idx+1} completed successfully")

        return {
            "plan": plan,
            "current_step_index": idx + 1,
            "scratchpad": [f"Step {idx+1} ({tool_name}): {output_summary}"],
            "datasets": new_datasets,
            "artifacts": new_artifacts,
            "workflow_steps": state.get("workflow_steps", []) + [workflow_step]
        }

    except Exception as e:
        error_msg = str(e)[:150]
        logger.error(f"Executor: Step {idx+1} failed - {error_msg}")
        
        step["status"] = "failed"
        step["result"] = error_msg

        # Continue to next step despite failure
        return {
            "plan": plan,
            "current_step_index": idx + 1,
            "scratchpad": [f"Step {idx+1} ({tool_name}): FAILED - {error_msg}"],
            "workflow_steps": state.get("workflow_steps", []) + [
                create_workflow_step(idx+1, tool_name, "failed", step.get("description", ""), error_msg)
            ]
        }


def responder_node(state: AgentState) -> Dict[str, Any]:
    """
    Generate final response summarizing what was done.
    Focus on user value and results, not internal processing details.
    """
    logger.info("Responder: Generating response")

    try:
        # Get what was actually produced
        datasets = state.get("datasets", {})
        artifacts = state.get("artifacts", {})
        workflow_steps = state.get("workflow_steps", [])
        
        # Count successful outputs (what the user cares about)
        completed_steps = [s for s in workflow_steps if s.get("status") == "completed"]
        new_datasets = {k: v for k, v in datasets.items() if k != "input"}
        
        # Check if we actually produced anything
        has_results = len(completed_steps) > 0 or len(new_datasets) > 0 or len(artifacts) > 0
        
        if not has_results:
            # Nothing was produced - give a simple user-friendly message
            return {"response": "I encountered an issue processing your request. Please try again or rephrase your request."}
        
        # Build summaries of what we produced (user-facing, no internal details)
        datasets_summary = summarize_datasets_for_llm(datasets)
        artifacts_summary = summarize_artifacts_for_llm(artifacts)
        
        # Create user-focused prompt - NO mention of errors, failures, or internal processing
        prompt = f"""You are Vulpix, a helpful data assistant. Tell the user what you accomplished for them.

**User's Request:**
{state['input']}

**Results Produced:**
{datasets_summary}

**Artifacts Created:**
{artifacts_summary}

Write a friendly, concise response that:
1. Confirms what was accomplished
2. Highlights the key results and their value
3. If new datasets were created, mention they can access/download them
4. Suggest what they could do next with these results

IMPORTANT: 
- Be positive and focus on value delivered
- Do NOT mention any errors, failures, or technical issues
- Do NOT mention internal processing steps
- Keep it brief and user-friendly (2-3 sentences max)
"""

        llm = get_llm()
        resp = llm.invoke(prompt)
        
        return {"response": resp.content}

    except Exception as e:
        logger.error(f"Responder failed: {e}")
        
        # Fallback - check if we have any outputs to report
        new_datasets = {k: v for k, v in state.get("datasets", {}).items() if k != "input"}
        artifacts = state.get("artifacts", {})
        
        if new_datasets or artifacts:
            return {"response": "Done! Your results are ready. You can download the processed data from the datasets section."}
        else:
            return {"response": "I encountered an issue processing your request. Please try again."}



def _extract(pattern: str, text: str) -> str:
    """Extract first match of pattern from text, or return empty string."""
    try:
        match = re.search(pattern, text)
        return match.group(1) if match else ""
    except:
        return ""


def _create_output_summary(tool_name: str, result: str) -> str:
    """Create a clean output summary based on tool type."""
    
    if "error" in result.lower():
        return "Operation encountered an error"
    
    if "balance" in tool_name:
        summary_text = _extract(r"Summary:\s*(.*?)\.\s*Dataset ID", result)
        return summary_text if summary_text else "Dataset balanced successfully"
    elif "impute" in tool_name:
        cells = _extract(r"Cells imputed:\s*(\d+)", result)
        return f"Imputed {cells} missing values" if cells else "Missing values handled"
    elif "train" in tool_name:
        return "Model training completed"
    elif "sample" in tool_name or "generate" in tool_name:
        rows = _extract(r"(\d+)\s*rows", result)
        return f"Generated {rows} rows" if rows else "Data generated"
    elif "visualize" in tool_name:
        return "Visualization created"
    elif "profile" in tool_name:
        return "Dataset profiled"
    elif "detect" in tool_name:
        count = _extract(r"(\d+)\s*outliers", result)
        return f"Detected {count} outliers" if count else "Outlier detection complete"
    elif "evaluate" in tool_name:
        score = _extract(r"Score:\s*([\d.]+)", result)
        return f"Evaluation complete (score: {score})" if score else "Evaluation complete"
    else:
        # Generic: take first 100 chars if result is long
        if len(result) > 100:
            return result[:97] + "..."
        return result
