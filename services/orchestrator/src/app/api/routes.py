"""FastAPI Routes for Orchestrator - Smart Routing + Fixed Persistence + SSE Streaming"""
import os
import uuid
import json
import logging
import asyncio
import requests
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from langchain_openai import ChatOpenAI

from ..models.schemas import (
    AgentRequest, AgentResponse,
    DatasetInfo, ArtifactInfo, WorkflowStep
)
from ..core.database import get_db
from ..core.conversation_manager import ConversationManager
from ..models.db_models import Base
from ..core.database import engine
from ...agent.graph import create_agent_graph
from ...agent.state import summarize_datasets_for_llm, summarize_artifacts_for_llm, get_dataset_preview, summarize_scratchpad
from ...agent.consultancy import run_consultancy_layer
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)

# Create tables on startup
Base.metadata.create_all(bind=engine)

router = APIRouter(prefix="/v1", tags=["agent"])

# Initialize Graph (Singleton)
agent_graph = create_agent_graph()


def get_llm():
    """Get LLM instance for intent detection and chat."""
    # Try OpenAI first
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.1)
    
    # Try Gemini
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=gemini_key, temperature=0.1)
        except ImportError:
            raise ValueError("langchain-google-genai not installed. Run: pip install langchain-google-genai")
    
    raise ValueError("OPENAI_API_KEY or GEMINI_API_KEY required")


def detect_intent(user_input: str, has_datasets: bool, chat_history: list) -> str:
    """
    Use LLM to detect if user input requires tool execution or just conversation.
    
    Returns:
        "tool_execution" - Needs Planner → Executor → Responder
        "chat_only" - Just respond with LLM (no tools needed)
    """
    
    # Build context
    recent_history = ""
    for msg in chat_history[-3:]:
        role = msg.get("role", "user")
        content = msg.get("content", "")[:100]
        recent_history += f"- {role}: {content}\n"
    
    prompt = f"""You are an intent classifier for a Data Copilot system.

## What is Data Copilot?
A tool that helps users work with their datasets. It can:
- Balance class distributions (oversample/undersample)
- Impute missing values
- Generate synthetic data
- Train ML models for prediction
- Detect and handle outliers
- Create visualizations/charts
- Profile dataset statistics
- Extend datasets with more rows
- Add LLM-generated columns
- Evaluate privacy risks

## Current State
User has datasets: {has_datasets}

## Recent Conversation
{recent_history if recent_history else "No previous messages"}

## User's Message
"{user_input}"

## Your Task
Classify this message as ONE of:
- "tool_execution" - User wants to PERFORM AN ACTION on their data (balance, train, generate, visualize, etc.)
- "chat_only" - User is asking a QUESTION, saying thanks, greeting, asking for explanation, or just chatting

Respond with ONLY "tool_execution" or "chat_only" - nothing else."""

    try:
        llm = get_llm()
        response = llm.invoke(prompt)
        result = response.content.strip().lower()
        
        # Validate response
        if "tool_execution" in result:
            return "tool_execution"
        elif "chat_only" in result:
            return "chat_only"
        else:
            # Default: if they have data and unclear, assume action
            return "tool_execution" if has_datasets else "chat_only"
            
    except Exception as e:
        logger.warning(f"Intent detection failed: {e}, defaulting based on context")
        # Fallback: simple heuristic
        action_words = ["balance", "train", "generate", "impute", "detect", "visualize", "extend"]
        if any(w in user_input.lower() for w in action_words):
            return "tool_execution"
        return "chat_only"


async def handle_chat_only(
    user_input: str,
    chat_history: list,
    datasets: dict,
    artifacts: dict
) -> str:
    """Handle chat-only requests without tool execution."""
    
    # Build context
    datasets_summary = summarize_datasets_for_llm(datasets)
    artifacts_summary = summarize_artifacts_for_llm(artifacts)
    
    # Get dataset preview (first 20 rows with column names)
    dataset_preview = get_dataset_preview(datasets, max_rows=20)
    
    # Format chat history
    history_text = ""
    for msg in chat_history[-5:]:
        role = msg.get("role", "user")
        content = msg.get("content", "")[:200]  # Truncate long messages
        history_text += f"{role.title()}: {content}\n"
    
    prompt = f"""You are Vulpix, you enable users to modify their csv datasets by using tools. You help users work with their data.Tools are available to balance class distributions, impute missing values, generate synthetic data, train ML models for prediction, detect and handle outliers, create visualizations/charts, profile dataset statistics, extend datasets with more rows, add LLM-generated columns, evaluate privacy risks.

## Conversation History
{history_text if history_text else "No previous messages."}

## User's Current Data (Summary)
{datasets_summary}

## Dataset Preview (First 20 Rows)
{dataset_preview}

## Artifacts Created
{artifacts_summary}

## User's Message
{user_input}

Respond helpfully. If the user seems to want to perform an action on their data (like balancing, generating synthetic data, etc.), suggest what they can ask you to do. Keep your response concise and friendly.
"""
    
    llm = get_llm()
    response = llm.invoke(prompt)
    return response.content


@router.post("/chat", response_model=AgentResponse)
async def chat_endpoint(
    request: AgentRequest,
    db: Session = Depends(get_db)
):
    """
    Interact with the Data Copilot Agent.
    
    Smart Routing:
    - Chat-only: Questions, greetings, explanations → Direct LLM response
    - Tool execution: Action requests → Full Planner → Executor → Responder
    """
    logger.info(f"Received request: {request.input}")

    conv_manager = ConversationManager(db)

    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # Load previous state
        chat_history = conv_manager.get_chat_history(thread_id, limit=10)
        persistent_state = conv_manager.get_persistent_state(thread_id)
        
        # Initialize datasets from previous state
        datasets = persistent_state.get("datasets", {})
        artifacts = persistent_state.get("artifacts", {})
        workflow_steps = persistent_state.get("workflow_steps", [])
        scratchpad = persistent_state.get("scratchpad", [])

        # If frontend sent a new dataset, add it
        if request.dataset_url:
            # Generate ID if frontend didn't provide one
            dataset_id = request.dataset_id or f"input_{str(uuid.uuid4())[:8]}"
            ds_name = request.dataset_name or "Uploaded Dataset"
            ds_info = {
                "id": dataset_id,
                "url": request.dataset_url,
                "name": ds_name,
                "description": "Original dataset uploaded by user",
                "source_tool": "upload",
                "row_count": None,
                "column_count": None,
                "created_at": datetime.utcnow().isoformat()
            }
            # Enrich metadata
            try:
                import pandas as pd
                import io
                from ...agent.state import enrich_dataset_metadata, compute_dataset_embedding
                resp = requests.get(request.dataset_url, timeout=30)
                resp.raise_for_status()
                # Parse universally
                try:
                    df = load_dataframe_from_content(resp.content, request.dataset_url)
                except Exception as e:
                    logger.error(f"Failed to load dataset content: {e}")
                    raise HTTPException(status_code=400, detail="Invalid dataset format")
                
                ds_info["row_count"] = len(df)
                ds_info["column_count"] = len(df.columns)
                
                meta = enrich_dataset_metadata(df, ds_name)
                ds_info.update(meta)
                
                embedding = compute_dataset_embedding(meta, ds_name)
                if embedding:
                    # In a real vector DB, we'd store the embedding and save the ID.
                    # For now, we store the vector directly in state or memory.
                    ds_info["embedding"] = embedding
            except Exception as e:
                logger.warning(f"Metadata enrichment failed for upload: {e}")
                
            datasets["input"] = ds_info

        # === SMART ROUTING ===
        intent = detect_intent(request.input, bool(datasets), chat_history)
        logger.info(f"Detected intent: {intent}")

        if intent == "tool_execution" and not datasets:
            msg = "I don't see any dataset in this thread. Please upload a dataset or reference one by name before running tools."
            try:
                conv_manager.save_conversation(
                    thread_id=thread_id,
                    user_id=request.user_id,
                    user_message=request.input,
                    assistant_response=msg,
                    state_snapshot={"datasets": datasets, "artifacts": artifacts},
                    is_chat_only=True
                )
            except Exception as e:
                logger.warning(f"Failed to save conversation: {e}")

            return AgentResponse(
                response=msg,
                thread_id=thread_id,
                datasets=_convert_datasets(datasets),
                artifacts=_convert_artifacts(artifacts),
                workflow_steps=_convert_workflow_steps(workflow_steps),
                plan=None
            )

        if intent == "chat_only":
            # Direct LLM response without tool execution
            response_text = await handle_chat_only(
                request.input, chat_history, datasets, artifacts
            )
            
            # Save conversation (chat-only mode)
            try:
                conv_manager.save_conversation(
                    thread_id=thread_id,
                    user_id=request.user_id,
                    user_message=request.input,
                    assistant_response=response_text,
                    state_snapshot={"datasets": datasets, "artifacts": artifacts},
                    is_chat_only=True
                )
            except Exception as e:
                logger.warning(f"Failed to save conversation: {e}")

            # Return response (keep existing state)
            return AgentResponse(
                response=response_text,
                thread_id=thread_id,
                datasets=_convert_datasets(datasets),
                artifacts=_convert_artifacts(artifacts),
                workflow_steps=_convert_workflow_steps(workflow_steps),
                plan=None
            )

        # === TOOL EXECUTION PATH ===
        # Build initial state with persistent data
        initial_state = {
            "input": request.input,
            "thread_id": thread_id,
            "user_id": request.user_id,
            "chat_history": chat_history,
            "datasets": datasets,
            "artifacts": artifacts,
            "workflow_steps": [],  # Fresh for this request (will be merged on save)
            "plan": [],
            "current_step_index": 0,
            "run_config": {},
            "scratchpad": []  # Fresh for this request (will be merged on save)
        }
        
        # --- DATA CONSULTANCY LAYER INTERCEPTION (Sync path) ---
        d_summary = summarize_datasets_for_llm(datasets)
        a_summary = summarize_artifacts_for_llm(artifacts)
        s_summary = summarize_scratchpad(initial_state.get("scratchpad", []), limit=3)
        
        enriched_prompt = run_consultancy_layer(request.input, d_summary, a_summary, s_summary)
        # We append it to scratchpad for context
        initial_state["scratchpad"].append(f"AI Consultant Advice Applied.")
        initial_state["input"] = enriched_prompt
        # --------------------------------------------------------

        # Run agent graph
        final_state = agent_graph.invoke(initial_state, config=config)

        response_text = final_state.get("response", "No response generated.")
        plan_snapshot = final_state.get("plan", [])

        # Save to database (full state merge)
        try:
            conv_manager.save_conversation(
                thread_id=thread_id,
                user_id=request.user_id,
                user_message=request.input,
                assistant_response=response_text,
                state_snapshot=final_state,
                is_chat_only=False
            )
        except Exception as e:
            logger.warning(f"Failed to save conversation: {e}")

        # Get merged state for response
        merged_state = conv_manager.get_persistent_state(thread_id)

        return AgentResponse(
            response=response_text,
            thread_id=thread_id,
            datasets=_convert_datasets(merged_state.get("datasets", {})),
            artifacts=_convert_artifacts(merged_state.get("artifacts", {})),
            workflow_steps=_convert_workflow_steps(merged_state.get("workflow_steps", [])),
            plan=plan_snapshot
        )

    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _convert_datasets(datasets: dict) -> dict:
    """Convert TypedDicts to Pydantic models."""
    result = {}
    for k, v in datasets.items():
        try:
            result[k] = DatasetInfo(
                id=v.get("id", ""),
                url=v.get("url", ""),
                name=v.get("name", k),
                description=v.get("description", ""),
                source_tool=v.get("source_tool"),
                row_count=v.get("row_count"),
                column_count=v.get("column_count"),
                created_at=v.get("created_at", datetime.utcnow().isoformat())
            )
        except Exception as e:
            logger.warning(f"Failed to convert dataset {k}: {e}")
    return result


def _convert_artifacts(artifacts: dict) -> dict:
    """Convert TypedDicts to Pydantic models."""
    result = {}
    for k, v in artifacts.items():
        try:
            result[k] = ArtifactInfo(
                id=v.get("id", ""),
                url=v.get("url", ""),
                type=v.get("type", "unknown"),
                filename=v.get("filename", ""),
                name=v.get("name", k),
                description=v.get("description", ""),
                source_tool=v.get("source_tool", ""),
                parameters_used=v.get("parameters_used", {}),
                metadata=v.get("metadata", {}),
                created_at=v.get("created_at", datetime.utcnow().isoformat())
            )
        except Exception as e:
            logger.warning(f"Failed to convert artifact {k}: {e}")
    return result


def _convert_workflow_steps(steps: list) -> list:
    """Convert TypedDicts to Pydantic models."""
    result = []
    for s in steps:
        try:
            result.append(WorkflowStep(
                step_id=s.get("step_id", 0),
                tool_name=s.get("tool_name", ""),
                status=s.get("status", "unknown"),
                title=s.get("title", s.get("tool_name", "").replace("_", " ").title()),
                input_summary=s.get("input_summary", ""),
                output_summary=s.get("output_summary"),
                dataset_produced=s.get("dataset_produced"),
                artifact_produced=s.get("artifact_produced"),
                metrics=s.get("metrics"),
                timestamp=s.get("timestamp", datetime.utcnow().isoformat())
            ))
        except Exception as e:
            logger.warning(f"Failed to convert workflow step: {e}")
    return result


@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "orchestrator"}


# ============================================================================
# SSE STREAMING ENDPOINT
# ============================================================================

@router.post("/chat/stream")
async def chat_stream_endpoint(
    request: AgentRequest,
    db: Session = Depends(get_db)
):
    """
    Stream agent execution to frontend via Server-Sent Events.
    
    Emits events:
    - {"type": "status", "message": "..."} - Status updates
    - {"type": "plan", "steps": [...]} - Execution plan
    - {"type": "step", "step_index": N, "tool_name": "...", "status": "..."} - Step execution
    - {"type": "trace", "message": "..."} - Trace messages
    - {"type": "response", "content": "...", "datasets": {...}, "artifacts": {...}} - Final response
    """
    
    async def event_generator():
        conv_manager = ConversationManager(db)
        thread_id = request.thread_id or str(uuid.uuid4())
        
        try:
            # Emit: Starting
            yield f"data: {json.dumps({'type': 'status', 'message': 'Initializing...'})}\n\n"
            await asyncio.sleep(0.01)  # Allow event to flush
            
            # Load state
            chat_history = conv_manager.get_chat_history(thread_id, limit=10)
            persistent_state = conv_manager.get_persistent_state(thread_id)
            
            datasets = persistent_state.get("datasets", {})
            artifacts = persistent_state.get("artifacts", {})
            
            # Handle new dataset
            if request.dataset_url:
                dataset_id = request.dataset_id or f"input_{str(uuid.uuid4())[:8]}"
                ds_name = request.dataset_name or "Uploaded Dataset"
                ds_info = {
                    "id": dataset_id,
                    "url": request.dataset_url,
                    "name": ds_name,
                    "description": "Original dataset uploaded by user",
                    "source_tool": "upload",
                    "row_count": None,
                    "column_count": None,
                    "created_at": datetime.utcnow().isoformat()
                }
                
                yield f"data: {json.dumps({'type': 'status', 'message': 'Extracting dataset metadata...'})}\n\n"
                await asyncio.sleep(0.01)
                
                # Enrich metadata
                try:
                    import pandas as pd
                    import io
                    import requests
                    from ...agent.state import enrich_dataset_metadata, compute_dataset_embedding
                    resp = requests.get(request.dataset_url, timeout=30)
                    resp.raise_for_status()
                    try:
                        df = load_dataframe_from_content(resp.content, request.dataset_url)
                    except Exception as e:
                        logger.error(f"Failed to load dataset content in stream: {e}")
                        yield f"data: {json.dumps({'type': 'error', 'message': 'Invalid dataset format'})}\n\n"
                        return
                        
                    ds_info["row_count"] = len(df)
                    ds_info["column_count"] = len(df.columns)
                    
                    meta = enrich_dataset_metadata(df, ds_name)
                    ds_info.update(meta)
                    
                    embedding = compute_dataset_embedding(meta, ds_name)
                    if embedding:
                        ds_info["embedding"] = embedding
                except Exception as e:
                    logger.warning(f"Metadata enrichment failed for stream upload: {e}")

                datasets["input"] = ds_info
                yield f"data: {json.dumps({'type': 'status', 'message': 'Dataset received'})}\n\n"

            # Emit active dataset indicator (#16)
            if datasets.get("input"):
                ds_name = datasets["input"].get("name", "Unknown")
                yield f"data: {json.dumps({'type': 'status', 'message': f'Working with: {ds_name}'})}\n\n"
            
            # Intent detection
            yield f"data: {json.dumps({'type': 'status', 'message': 'Understanding your request...'})}\n\n"
            await asyncio.sleep(0.01)
            
            intent = detect_intent(request.input, bool(datasets), chat_history)
            
            if intent == "tool_execution" and not datasets:
                msg = "I don't see any dataset in this thread. Please upload a dataset or reference one by name before running tools."
                yield f"data: {json.dumps({'type': 'status', 'message': 'Dataset required'})}\n\n"
                yield f"data: {json.dumps({'type': 'response', 'content': msg, 'thread_id': thread_id})}\n\n"
                
                try:
                    conv_manager.save_conversation(
                        thread_id=thread_id,
                        user_id=request.user_id,
                        user_message=request.input,
                        assistant_response=msg,
                        state_snapshot={"datasets": datasets, "artifacts": artifacts},
                        is_chat_only=True
                    )
                except Exception as e:
                    logger.warning(f"Failed to save conversation: {e}")
                return
            
            if intent == "chat_only":
                yield f"data: {json.dumps({'type': 'status', 'message': 'Generating response...'})}\n\n"
                response_text = await handle_chat_only(request.input, chat_history, datasets, artifacts)
                
                yield f"data: {json.dumps({'type': 'response', 'content': response_text, 'thread_id': thread_id})}\n\n"
                return
            
            # Tool execution path
            yield f"data: {json.dumps({'type': 'status', 'message': 'Planning execution...'})}\n\n"
            await asyncio.sleep(0.01)
            
            # Build initial state
            initial_state = {
                "input": request.input,
                "thread_id": thread_id,
                "user_id": request.user_id,
                "chat_history": chat_history,
                "datasets": datasets,
                "artifacts": artifacts,
                "workflow_steps": [],
                "plan": [],
                "current_step_index": 0,
                "run_config": {},
                "scratchpad": []
            }
            
            # --- DATA CONSULTANCY LAYER INTERCEPTION (SSE path) ---
            yield f"data: {json.dumps({'type': 'status', 'message': 'AI Data Consultant is analyzing...'})}\n\n"
            await asyncio.sleep(0.01)
            
            d_summary = summarize_datasets_for_llm(datasets)
            a_summary = summarize_artifacts_for_llm(artifacts)
            s_summary = summarize_scratchpad(initial_state.get("scratchpad", []), limit=3)
            
            enriched_prompt = run_consultancy_layer(request.input, d_summary, a_summary, s_summary)
            
            if enriched_prompt != request.input:
                 # Extract just the advice portion for the frontend card
                 advice_text = enriched_prompt
                 if '--- AI DATA CONSULTANT ADVICE ---' in enriched_prompt:
                     advice_text = enriched_prompt.split('--- AI DATA CONSULTANT ADVICE ---', 1)[1].strip()
                 
                 yield f"data: {json.dumps({'type': 'consultant_advice', 'content': advice_text})}\n\n"
                 await asyncio.sleep(0.01)
                 
                 initial_state["scratchpad"].append(f"AI Consultant Advice Applied.")
                 initial_state["consultant_advice"] = advice_text
                 initial_state["input"] = enriched_prompt
            # --------------------------------------------------------
            
            yield f"data: {json.dumps({'type': 'status', 'message': 'Planning execution...'})}\n\n"
            await asyncio.sleep(0.01)
            
            # Import node functions for step-by-step execution
            from ...agent.nodes import planner_node, tool_executor_node, responder_node
            
            # Run planner
            plan_result = planner_node(initial_state)
            initial_state.update(plan_result)
            
            plan = initial_state.get("plan", [])
            
            if plan:
                # Emit plan
                plan_summary = [{"tool_name": s.get("tool_name", ""), "description": s.get("description", "")} for s in plan]
                yield f"data: {json.dumps({'type': 'plan', 'steps': plan_summary, 'total_steps': len(plan)})}\n\n"
                await asyncio.sleep(0.01)
                
                # Execute each step
                current_state = initial_state.copy()
                
                while current_state.get("current_step_index", 0) < len(plan):
                    idx = current_state["current_step_index"]
                    step = plan[idx]
                    
                    # Emit step start with descriptive phase message (#17)
                    yield f"data: {json.dumps({'type': 'step', 'step_index': idx, 'total_steps': len(plan), 'tool_name': step.get('tool_name', ''), 'description': step.get('description', ''), 'status': 'running'})}\n\n"
                    tool_display_name = step.get('tool_name', '').replace('_', ' ')
                    yield f"data: {json.dumps({'type': 'status', 'message': f'Loading data for {tool_display_name}...'})}\n\n"
                    await asyncio.sleep(0.01)
                    
                    # Execute step
                    step_result = tool_executor_node(current_state)
                    current_state.update(step_result)
                    
                    # Emit step complete with metrics and trace (#3)
                    workflow_steps = current_state.get("workflow_steps", [])
                    last_step = workflow_steps[-1] if workflow_steps else {}
                    
                    yield f"data: {json.dumps({'type': 'step', 'step_index': idx, 'total_steps': len(plan), 'tool_name': step.get('tool_name', ''), 'status': last_step.get('status', 'completed'), 'output_summary': last_step.get('output_summary', ''), 'metrics': last_step.get('metrics', {}), 'trace': last_step.get('trace', [])})}\n\n"
                    
                    # Emit trace if available
                    scratchpad = current_state.get("scratchpad", [])
                    if scratchpad:
                        last_trace = scratchpad[-1] if scratchpad else ""
                        if last_trace:
                            yield f"data: {json.dumps({'type': 'trace', 'message': str(last_trace)})}\n\n"
                    
                    await asyncio.sleep(0.01)
                
                # Run responder
                yield f"data: {json.dumps({'type': 'status', 'message': 'Generating summary...'})}\n\n"
                final_result = responder_node(current_state)
                current_state.update(final_result)
                
            else:
                # No plan - just use responder
                final_result = responder_node(initial_state)
                current_state = initial_state
                current_state.update(final_result)
            
            # Save to database
            try:
                conv_manager.save_conversation(
                    thread_id=thread_id,
                    user_id=request.user_id,
                    user_message=request.input,
                    assistant_response=current_state.get("response", ""),
                    state_snapshot=current_state,
                    is_chat_only=False
                )
            except Exception as e:
                logger.warning(f"Failed to save conversation: {e}")
            
            # Emit final response
            final_datasets = current_state.get("datasets", {})
            final_artifacts = current_state.get("artifacts", {})
            
            # Convert to JSON-serializable format
            datasets_json = {k: v for k, v in final_datasets.items()}
            artifacts_json = {k: v for k, v in final_artifacts.items()}
            workflow_steps_json = current_state.get("workflow_steps", [])
            
            response_data = {
                'type': 'response', 
                'content': current_state.get('response', ''), 
                'thread_id': thread_id, 
                'datasets': datasets_json, 
                'artifacts': artifacts_json, 
                'workflow_steps': workflow_steps_json,
                'consultant_advice': current_state.get('consultant_advice', '')
            }
            
            yield f"data: {json.dumps(response_data)}\n\n"
            
        except Exception as e:
            logger.error(f"SSE stream error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'message': 'An error occurred. Please try again.'})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

