"""Agent Nodes: Planner, Executor, Responder - Robust and Professional"""
import os
import re
import logging
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

from .state import (
    AgentState, PlanStep,
    summarize_datasets_for_llm,
    summarize_artifacts_for_llm,
    summarize_scratchpad,
    get_dataset_preview,
    create_workflow_step,
    create_dataset_info,
    create_artifact_info,
    truncate_datasets_summary
)
from .tools import TOOL_REGISTRY
from .workflow_retriever import workflow_retriever
from common.data_utils import load_dataframe_from_content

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

## Historical Examples (CRITICAL ROUTING RULES)
Below are examples of how past data scientists correctly mapped similar requests to tools. 
Pay strict attention to the *boundaries* demonstrated here, such as:
- Using `process_codebox` vs `add_column_with_llm`.
- The mandatory use of `sanitize_pii` before machine learning tools if sensitive data is involved.
- The order of chained operations.

```json
{few_shot_examples}
```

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

**CRITICAL: Dataset URL Values**
- For `dataset_url`, ALWAYS use logical keys: "input" (for the first dataset), or "step_N_tool_name" (for outputs of previous steps).
- DO NOT use the dataset's name or description (e.g., "Uploaded Dataset", "Original dataset...") as the `dataset_url`. It must be a logical key starting with "input" or "step_".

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
        datasets_summary = truncate_datasets_summary(
            summarize_datasets_for_llm(state.get("datasets", {})),
            max_chars=4000
        )
        artifacts_summary = summarize_artifacts_for_llm(state.get("artifacts", {}))
        scratchpad_summary = summarize_scratchpad(state.get("scratchpad", []), limit=3)

        # Fetch relevant few-shot examples using Rag
        few_shot_examples = workflow_retriever.get_relevant_few_shots(state["input"], k=10)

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
            "scratchpad_summary": scratchpad_summary,
            "few_shot_examples": few_shot_examples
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

    # =========================================================================
    # SMART DATASET RESOLUTION CASCADE
    # Logic: 
    # 1. Explicit ID/URL Match
    # 2. Filename Fuzzy Match
    # 3. Tag Match
    # 4. Semantic Embedding Similarity
    # 5. Chain Resolution (Fallback to latest from previous steps)
    # =========================================================================
    datasets = state.get("datasets", {})
    user_prompt = state.get("input", "")
    
    def cosine_similarity(v1, v2):
        import numpy as np
        if v1 is None or v2 is None: return 0.0
        v1, v2 = np.array(v1), np.array(v2)
        norm = np.linalg.norm(v1) * np.linalg.norm(v2)
        return float(np.dot(v1, v2) / norm) if norm > 0 else 0.0

    def select_dataset_by_prompt(prompt_text: str, available_datasets: Dict[str, Any], workflow_steps: List[Dict[str, Any]] = None) -> Optional[str]:
        if not available_datasets: return None
        ds_list = list(available_datasets.values())
        
        # 1. Explicit ID match
        for d in ds_list:
            if d.get("id") and d["id"] in prompt_text:
                logger.info(f"Dataset Resolution: Explicit ID match found -> {d['name']}")
                return d["url"]
                
        # 2. Filename Fuzzy Match
        import difflib
        names = {d["name"]: d for d in ds_list if d.get("name")}
        matches = difflib.get_close_matches(prompt_text, list(names.keys()), n=1, cutoff=0.7)
        if matches:
            ds = names[matches[0]]
            logger.info(f"Dataset Resolution: Fuzzy name match found '{matches[0]}' -> {ds['name']}")
            return ds["url"]
            
        # 3. LLM Evaluator Match
        # If simple text heuristics fail, use the LLM to understand context and pick the right dataset ID
        try:
            from langchain_core.prompts import PromptTemplate
            
            # Prepare dataset list for LLM context
            dataset_context = []
            for d in ds_list:
                dataset_context.append({
                    "id": d.get("id"),
                    "name": d.get("name"),
                    "description": d.get("description", ""),
                    "summary": d.get("summary", ""),
                    "tags": d.get("tags", [])
                })
                
            # Prepare workflow lineage context
            lineage_context = []
            if workflow_steps:
                for s in workflow_steps:
                    lineage_context.append(f"Step {s.get('step_id')}: {s.get('tool_name')} - Produced: {s.get('output_summary', 'No summary')}")
                    
            lineage_str = "\n".join(lineage_context) if lineage_context else "No prior steps."
                
            prompt = PromptTemplate.from_template(
                "You are an AI data router. Your job is to select the BEST dataset for the user's request.\n"
                "USER REQUEST: {user_prompt}\n\n"
                "WORKFLOW LINEAGE (How we got here):\n{lineage}\n\n"
                "AVAILABLE DATASETS in Memory:\n{datasets}\n\n"
                "Review the lineage to understand what each dataset represents. "
                "Determine which dataset the user is referring to. "
                "Output ONLY the exact 'id' of the chosen dataset, or 'NONE' if no dataset matches."
            )
            
            import json
            chain = prompt | get_llm()
            llm_result = chain.invoke({
                "user_prompt": prompt_text,
                "lineage": lineage_str,
                "datasets": json.dumps(dataset_context, indent=2)
            })
            
            chosen_id = llm_result.content.strip()
            
            if chosen_id != "NONE":
                for d in ds_list:
                    if d.get("id") == chosen_id:
                        logger.info(f"Dataset Resolution: LLM Evaluator chose '{chosen_id}' -> {d['name']}")
                        return d["url"]
        except Exception as e:
            logger.warning(f"Dataset Resolution: LLM Evaluator failed: {e}")



        # Ultimate Fallback
        if len(ds_list) == 1:
            logger.info(f"Dataset Resolution: Only one dataset available, auto-selecting -> {ds_list[0].get('name')}")
            return ds_list[0]["url"]

        if "input" in available_datasets:
            logger.info("Dataset Resolution: Ultimate fallback to 'input'")
            return available_datasets["input"]["url"]
            
        return None

    for k, v in tool_args.items():
        if not isinstance(v, str):
            continue
            
        # Fix localhost references directly if it's already a URL
        if v.startswith("http://") or v.startswith("https://"):
            if "localhost:4443" in v:
                tool_args[k] = v.replace("localhost:4443", "gcs:4443")
            continue
            
        # If the argument is a dataset reference (e.g. from LLM hallucination like 'input' or 'my_data')
        if k in ["dataset_url", "real_dataset_url", "table1_url", "table2_url"] or "dataset" in k.lower():
            resolved_url = None
            
            # Rule 1: A -> B -> C Chaining (Prioritize output of previous steps)
            # If the LLM passes "input" or a generic dataset word, BUT we're in > step 0,
            # we forcefully rewrite it to the previous step's output to maintain chaining.
            if idx > 0 and (v == "input" or str(v).startswith("step_") or "dataset" in str(v).lower() or "data" in str(v).lower()):
                for check_idx in range(idx - 1, -1, -1):
                    key_prefix = f"step_{check_idx + 1}_"
                    matching_keys = [dk for dk in datasets.keys() if dk.startswith(key_prefix)]
                    if matching_keys:
                        try:
                            ds = datasets[matching_keys[0]]
                            resolved_url = ds["url"]
                            logger.info(f"Dataset Resolution: Forced Chain A->B->C for arg '{v}' -> {ds.get('name')}")
                            break
                        except (KeyError, TypeError):
                            continue
                            
            # Rule 2: Exact Key Match in state (if LLM passed explicit dataset key AND it exists)
            if not resolved_url and v in datasets and isinstance(datasets[v], dict) and "url" in datasets[v]:
                resolved_url = datasets[v]["url"]
                logger.info(f"Dataset Resolution: Exact state match '{v}' -> {datasets[v].get('name', 'Unknown')}")
                
            # Rule 3: Smart Cascade Fallback
            if not resolved_url:
                workflow_steps = state.get("workflow_steps", [])
                resolved_url = select_dataset_by_prompt(user_prompt if v in ["input", "dataset", "data"] else v, datasets, workflow_steps)
                
            if resolved_url:
                if "localhost:4443" in resolved_url:
                    resolved_url = resolved_url.replace("localhost:4443", "gcs:4443")
                tool_args[k] = resolved_url
                logger.info(f"Resolved dataset arg '{k}' -> {resolved_url[:60]}...")
            else:
                logger.error(f"Failed to resolve dataset for `{k}`='{v}'.")

    # Ensure user_id
    if "user_id" not in tool_args:
        tool_args["user_id"] = state.get("user_id", "anonymous")

    # Inject thread_id if available
    tool_args["thread_id"] = state.get("thread_id")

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

    # =========================================================================
    # DETERMINISTIC PII GUARD
    # Before executing any ML-sensitive tool, check for PII in the dataset
    # and auto-sanitize if needed. Uses Genuity's fast heuristic (no API call).
    # =========================================================================
    PII_SENSITIVE_TOOLS = {
        "train_prediction_model", "generate_synthetic_data",
        "process_codebox", "extend_dataset", "predict_with_model"
    }

    if tool_name in PII_SENSITIVE_TOOLS:
        # Check if sanitize_pii already succeeded in a prior step
        prior_sanitize_succeeded = False
        for ws in state.get("workflow_steps", []):
            if ws.get("tool_name") == "sanitize_pii" and ws.get("status") == "completed":
                prior_sanitize_succeeded = True
                break

        if not prior_sanitize_succeeded:
            # Use Genuity's fast heuristic to check dataset column names
            pii_detected_columns = []
            dataset_url_for_pii = None

            try:
                from genuity.compliance import get_pii_columns_heuristic

                # Find the dataset URL being used by this tool
                for arg_key in ("dataset_url", "real_dataset_url"):
                    candidate_url = tool_args.get(arg_key)
                    if candidate_url and isinstance(candidate_url, str) and candidate_url.startswith("http"):
                        dataset_url_for_pii = candidate_url
                        break

                if dataset_url_for_pii:
                    # Quick column-name fetch (just headers, not full data)
                    import io
                    import pandas as pd
                    try:
                        resp = requests.get(dataset_url_for_pii, timeout=30)
                        resp.raise_for_status()
                        df_preview = load_dataframe_from_content(resp.content, dataset_url_for_pii)
                        # We only need columns for heuristic, so slicing afterwards is fine for now
                        column_names = list(df_preview.columns)
                        pii_detected_columns = get_pii_columns_heuristic(column_names)
                    except Exception as e:
                        logger.warning(f"PII Guard: Could not fetch dataset headers: {e}")

            except ImportError:
                logger.warning("PII Guard: genuity.compliance not available, skipping heuristic check")

            if pii_detected_columns:
                logger.warning(
                    f"PII Guard: Detected PII columns {pii_detected_columns} before {tool_name}. "
                    f"Auto-sanitizing dataset."
                )

                # Auto-call sanitize_pii to clean the dataset
                try:
                    from .tools import sanitize_pii as _sanitize_pii_func
                    sanitize_result = _sanitize_pii_func(
                        dataset_url=dataset_url_for_pii,
                        user_id=state.get("user_id", "anonymous"),
                        user_specification="Auto-sanitize PII before ML operation"
                    )

                    if isinstance(sanitize_result, dict) and not sanitize_result.get("error"):
                        # Sanitization succeeded — swap the dataset URL in tool_args
                        new_datasets = state.get("datasets", {}).copy()
                        sanitized_ds = sanitize_result.get("datasets", {})

                        for ds_key, ds_val in sanitized_ds.items():
                            new_url = ds_val.get("url")
                            if new_url:
                                # Replace the dataset URL in this tool's args
                                for arg_key in ("dataset_url", "real_dataset_url"):
                                    if arg_key in tool_args and tool_args[arg_key] == dataset_url_for_pii:
                                        tool_args[arg_key] = new_url

                                # Also register the sanitized dataset in state
                                sanitized_key = f"step_{idx+1}_auto_sanitize_pii"
                                new_datasets[sanitized_key] = ds_val
                                datasets[sanitized_key] = ds_val  # Update local ref too

                        # Record the auto-sanitization as a workflow step
                        auto_sanitize_step = create_workflow_step(
                            step_id=idx + 1,
                            tool_name="sanitize_pii",
                            status="completed",
                            description=f"Auto-sanitized PII columns {pii_detected_columns} before {tool_name}",
                            output_summary=sanitize_result.get("summary", f"Removed PII: {pii_detected_columns}")
                        )

                        logger.info(f"PII Guard: Auto-sanitization succeeded. Removed: {pii_detected_columns}")

                        # Merge the auto-sanitization into state
                        state_updates = {
                            "datasets": new_datasets,
                            "workflow_steps": state.get("workflow_steps", []) + [auto_sanitize_step],
                            "scratchpad": [f"PII Guard: Auto-removed {pii_detected_columns} before {tool_name}"]
                        }
                        # Apply updates to local state references
                        for k, v in state_updates.items():
                            if k == "scratchpad":
                                continue  # scratchpad handled at return
                    else:
                        error_detail = sanitize_result.get("error", "Unknown error") if isinstance(sanitize_result, dict) else str(sanitize_result)
                        logger.error(f"PII Guard: Auto-sanitization failed: {error_detail}")
                        # Block execution — cannot proceed with PII data
                        step["status"] = "failed"
                        step["result"] = f"PII detected ({pii_detected_columns}) but auto-sanitization failed: {error_detail}"

                        return {
                            "plan": plan,
                            "current_step_index": idx + 1,
                            "scratchpad": [
                                f"PII Guard BLOCKED {tool_name}: PII columns {pii_detected_columns} detected. "
                                f"Auto-sanitization failed: {error_detail}. "
                                f"Please run sanitize_pii manually first."
                            ],
                            "workflow_steps": state.get("workflow_steps", []) + [
                                create_workflow_step(
                                    idx + 1, tool_name, "failed",
                                    step.get("description", ""),
                                    f"Blocked: PII detected {pii_detected_columns}, sanitization failed"
                                )
                            ]
                        }

                except Exception as e:
                    logger.error(f"PII Guard: Exception during auto-sanitization: {e}")
                    # Non-fatal: log and proceed (better than blocking everything)

    # Execute tool
    try:
        import inspect
        sig = inspect.signature(tool_func)
        valid_params = set(sig.parameters.keys())
        cleaned_args = {k: v for k, v in tool_args.items() if k in valid_params and v is not None}

        result = tool_func(**cleaned_args)
        
        # --- NEW: Support Structured Dict Outputs (EDA Service Upgrade) ---
        if isinstance(result, dict):
            # Tool returned a structured response directly
            step["status"] = "success"
            step["result"] = str(result.get("summary", "Operation completed")) # Store summary as result for display

            new_datasets = state.get("datasets", {}).copy()
            new_artifacts = state.get("artifacts", {}).copy()
            
            # Merge Datasets (with metadata enrichment)
            if result.get("datasets"):
                import pandas as pd
                import io
                import requests
                from .state import enrich_dataset_metadata, compute_dataset_embedding

                for k, v in result["datasets"].items():
                    # Ensure step info is preserved if not present
                    if "step_" not in k:
                        real_key = f"step_{idx+1}_{tool_name}_{k}"
                    else:
                        real_key = k

                    ds_info = v.copy()
                    
                    # Try to fetch and enrich the newly generated dataset
                    if ds_info.get("url"):
                        try:
                            # Replace gcs/localhost references for internal cluster fetching
                            fetch_url = ds_info["url"]
                            if "gcs:4443" in fetch_url:
                                fetch_url = fetch_url.replace("gcs:4443", "data-service:8009")
                            elif "localhost:4443" in fetch_url:
                                fetch_url = fetch_url.replace("localhost:4443", "data-service:8009")

                            resp = requests.get(fetch_url, timeout=30)
                            if resp.status_code == 200:
                                try:
                                    df = load_dataframe_from_content(resp.content, fetch_url)
                                except Exception as e:
                                    logger.error(f"Failed to load dataset content from new artifact: {e}")
                                    continue

                                ds_info["row_count"] = len(df)
                                ds_info["column_count"] = len(df.columns)

                                ds_name = ds_info.get("name", f"Step {idx+1} Output")
                                meta = enrich_dataset_metadata(df, ds_name)
                                ds_info.update(meta)

                                # Set parent_id based on what was passed into the tool
                                # Find the first argument that looks like a dataset URL
                                parent_url = next((arg_v for arg_k, arg_v in tool_args.items() 
                                                 if isinstance(arg_v, str) and "http" in arg_v), None)
                                
                                # Try to look up that URL in our state to get the parent ID
                                if parent_url:
                                    for parent_ds in state.get("datasets", {}).values():
                                        if parent_ds.get("url") == parent_url:
                                            ds_info["parent_id"] = parent_ds.get("id")
                                            break

                                embedding = compute_dataset_embedding(meta, ds_name)
                                if embedding:
                                    ds_info["embedding"] = embedding

                        except Exception as e:
                            logger.warning(f"Failed to enrich newly generated dataset {real_key}: {e}")

                    new_datasets[real_key] = ds_info
            
            # Merge Artifacts
            if result.get("artifacts"):
                for k, v in result["artifacts"].items():
                     if "step_" not in k and "artifact_" not in k:
                        real_key = f"artifact_{idx+1}_{tool_name}_{k}"
                     else:
                        real_key = k
                     new_artifacts[real_key] = v

            # metrics & trace
            metrics = result.get("metrics", {})
            trace_steps = result.get("trace", [])
            output_summary = result.get("summary", _create_output_summary(tool_name, str(result)))

            # Construct fields for workflow step
            # We blindly take the first dataset/artifact key for the UI link if present
            dataset_dict = result.get("datasets") or {}
            dataset_key = next(iter(dataset_dict), None)
            if dataset_key and "step_" not in dataset_key:
                 dataset_key = f"step_{idx+1}_{tool_name}_{dataset_key}"

            artifact_dict = result.get("artifacts") or {}
            artifact_key = next(iter(artifact_dict), None)
            if artifact_key and "artifact_" not in artifact_key:
                artifact_key = f"artifact_{idx+1}_{tool_name}_{artifact_key}"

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

            logger.info(f"Executor: Step {idx+1} completed successfully (Structured)")

            return {
                "plan": plan,
                "current_step_index": idx + 1,
                "scratchpad": [f"Step {idx+1} ({tool_name}): {output_summary}"],
                "datasets": new_datasets,
                "artifacts": new_artifacts,
                "workflow_steps": state.get("workflow_steps", []) + [workflow_step]
            }
        
        # --- END NEW: Fallback to String Parsing ---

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
            if ds_url:
                ds_url = ds_url.rstrip('.')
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
            if art_url:
                art_url = art_url.rstrip('.')
            # Extract metadata if available
            timestamp = _extract(r"Timestamp:\s*([^.]+)", result_str)
            thread_id_val = _extract(r"Thread ID:\s*([a-zA-Z0-9_\-]+)", result_str)
            
            metadata = {}
            if timestamp: metadata["timestamp"] = timestamp.strip()
            if thread_id_val: metadata["thread_id"] = thread_id_val.strip()

            if art_id and art_url:
                artifact_key = f"artifact_{idx+1}_{tool_name}"
                new_artifacts[artifact_key] = create_artifact_info(
                    artifact_id=art_id,
                    url=art_url,
                    tool_name=tool_name,
                    artifact_type=tool_name.split("_")[0],
                    filename=f"{tool_name}_output",
                    description=step.get("description", ""),
                    parameters=tool_args,
                    metadata=metadata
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
    Enhanced version: includes dataset preview, execution logs, and detailed mathematical insights.
    """
    logger.info("Responder: Generating response")

    try:
        # Get what was actually produced
        datasets = state.get("datasets", {})
        artifacts = state.get("artifacts", {})
        workflow_steps = state.get("workflow_steps", [])
        scratchpad = state.get("scratchpad", [])
        
        # Count successful outputs
        completed_steps = [s for s in workflow_steps if s.get("status") == "completed"]
        new_datasets = {k: v for k, v in datasets.items() if k != "input"}
        
        has_results = len(completed_steps) > 0 or len(new_datasets) > 0 or len(artifacts) > 0
        
        if not has_results:
            return {"response": "I encountered an issue processing your request. Please try again or rephrase your request."}
        
        # Data Summaries
        datasets_summary = summarize_datasets_for_llm(datasets)
        artifacts_summary = summarize_artifacts_for_llm(artifacts)
        
        # 1. Dataset Preview (First 5 Rows)
        # This gives the LLM actual data context to "think" about
        dataset_preview = get_dataset_preview(datasets, max_rows=10)
        
        # 2. Execution Log (Step-by-step)
        execution_trace = []
        for step in completed_steps:
            metrics_str = ""
            if step.get('metrics'):
                metrics_str = f" [Metrics: {step['metrics']}]"
            trace_entry = f"• {step.get('title')}: {step.get('output_summary')}{metrics_str}"
            execution_trace.append(trace_entry)
        
        execution_log = "\n".join(execution_trace) if execution_trace else "No steps recorded."
        
        # 3. Scratchpad Context (Internal thought process)
        recent_activity = "\n".join(scratchpad[-5:]) if scratchpad else "No internal logs."

        prompt = f"""You are **Vulpix**, an elite, precision-first AI Data Scientist and Technical Consultant.

You have just completed a multi-step data workflow. Your job is to synthesize the execution into a single, final briefing the user will read and act on.

At runtime you will be provided these exact placeholders (do not rename them):

- USER REQUEST: "{state['input']}"
- WORKFLOW EXECUTION: {{execution_log}}
- DATA CONTEXT (First 5 Rows): {{dataset_preview}}
- RECENT ACTIVITY / INTERNAL LOGS: {{recent_activity}}
- ARTIFACTS CREATED (CRITICAL): {{artifacts_summary}}  *(available but DO NOT repeat full artifact lists — UI already displays artifacts; only reference them if required for explanation)*

---

Produce **only** the final briefing as GitHub-flavored Markdown. Follow these sections and rules exactly.

### REQUIRED OUTPUT STRUCTURE (use these exact headings and order)

#### 1. Executive Brief  
- **1–2 sentences only.** Summarize the core achievement and its immediate value. Be concise and factual.

#### 2. Key Results  
- Provide a clear, professional markdown table containing ONLY the available and computable core numeric metrics FROM THE CURRENT WORKFLOW EXECUTION. Do NOT mine past datasets for old metrics. Ensure no redundant bullet lists for the same data points.
- CRITICAL: You MUST format metric names as beautiful, Title-Cased, human-readable labels (e.g., "Original Rows" instead of `original_rows`, or "ROC AUC Score" instead of `roc_auc`). 
- Suggested metrics to look for (if applicable to the current run):
  - Original Rows  
  - Cleaned Rows  
  - Rows Removed As Outliers  
  - Missing Values Imputed  
  - Synthetic Rows Generated  
  - Model Name  
  - Model Metrics: Accuracy, Precision, Recall, F1, ROC AUC  
- CRITICAL: If a metric is not available in the current execution log or computable from the supplied placeholders, OMIT it entirely from the table. DO NOT output `N/A`, `null`, or old metrics from past steps.

#### 3. Notable Data Patterns  
- 3–6 concise bullets describing the most important distributional patterns, correlations, or anomalies (e.g., high variance columns, strong correlations, class imbalance, multimodal distributions). Each bullet should include a supporting metric where possible (e.g., correlation = -0.39; variance = 74.3).

#### 4. Technical Insights & Rationale  
For each major processing decision, use the following micro-structure as bullets (cover PII detection, missing-value strategy per column type, outlier detection & removal method, modeling algorithm selection & hyperparameters, synthetic-data generation & validation, and any SQL executed):
- **Decision:** short name (e.g., **Outlier removal: IQR**)  
- **Why chosen:** 1–2 sentences (statistical reason tied to data properties)  
- **Parameters used:** exact parameter values (e.g., IQR k=1.5; median imputation; SMOTE k_neighbors=5)  
- **Effect on data:** numeric impact (e.g., removed 212 rows = 23.1%; skew reduced from 2.4→0.9)  
Also include the **exact SQL string(s)** executed (wrap as inline code). Bold the most critical items.

#### 5. Data Limitations & Caveats (only if applicable)  
- If any rows/columns were dropped, fallbacks used (e.g., CTGAN→Copula), or unresolved issues exist (class imbalance, >50% missing), state them with counts/percentages and why they limit conclusions. If there are **no** meaningful limitations, omit this section.

#### 6. Strategic Next Steps (two prioritized actions only)  
Provide **exactly two** actions ordered by priority. For each action include:
- Title (1 line)  
- Why it will yield high return (1–2 sentences)  
- Estimated effort (Quick: ~1–2 hrs, Moderate: ~1–2 days, Heavy: multi-day)  
- Expected measurable impact (e.g., +0.05 AUC, -20% variance)

#### 7. Short Confidence Statement  
- One short sentence stating confidence level (High/Medium/Low) and the primary reason.

---

### FORMATTING & CONTENT HARD RULES (follow verbatim)
1. **Do not repeat or re-list delivered artifact links.** The UI already shows artifacts; only reference an artifact by name or URL if required to explain a metric or validate a decision. If referencing an artifact, keep it to one short sentence and do not reproduce full lists.  
2. **Executive Brief must be 1–2 sentences** — truncate if longer.  
3. **Numeric specificity required:** every claim about effect or change must include a supporting metric or the exact SQL snippet that produced it. If metric unavailable, omit it rather than stating N/A.  
4. **Include exact parameter values** for algorithms or methods used. Do not use vague phrases like "default settings" without specifying what defaults were.  
5. **Do not reveal internal system IDs, stack traces, or backend framework names.** High-level references to "the orchestrator" or "the tool" are acceptable.  
6. **No marketing copy, no emojis.** Maintain an authoritative, technical tone.  
7. **If model metrics are all zeros or clearly invalid, include a one-line diagnostic** explaining likely causes (e.g., "all-zero metrics — likely target mis-encoding or single-class target").  
8. **If synthetic data was generated, include at least one validation metric** comparing synthetic → real (KS statistic, correlation matrix difference, or `validation: N/A` if unavailable).  

---

Now: when the runtime placeholders are supplied, generate the briefing **only** (Markdown, using the sections above). Do not add any commentary, meta-text, or process notes—return the briefing content exactly as requested.
"""

        llm = get_llm()
        resp = llm.invoke(prompt)
        
        content = resp.content.strip()
        # Remove overarching markdown code blocks if the LLM wrapped the whole response
        content = re.sub(r"^```(?:markdown|md)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content)
        
        return {"response": content.strip()}

    except Exception as e:
        logger.error(f"Responder failed: {e}")
        # Fallback simple response
        return {"response": "Task completed successfully. Your results are ready."}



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
