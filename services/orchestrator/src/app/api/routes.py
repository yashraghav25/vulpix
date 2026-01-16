"""FastAPI Routes for Orchestrator"""
import uuid
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from ..models.schemas import AgentRequest, AgentResponse
from ..core.database import get_db
from ..core.conversation_manager import ConversationManager
from ..models.db_models import Base
from ..core.database import engine
from ...agent.graph import create_agent_graph

logger = logging.getLogger(__name__)

# Create tables on startup
Base.metadata.create_all(bind=engine)

router = APIRouter(prefix="/v1", tags=["agent"])

# Initialize Graph (Singleton pattern for this simpler setup)
agent_graph = create_agent_graph()

@router.post("/chat", response_model=AgentResponse)
async def chat_endpoint(
    request: AgentRequest,
    db: Session = Depends(get_db)
):
    """
    Interact with the Data Copilot Agent.
    """
    logger.info(f"Received request: {request.input}")

    # Initialize conversation manager
    conv_manager = ConversationManager(db)

    # Generate or use provided thread_id
    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # Load conversation history from database
        chat_history = conv_manager.get_chat_history(thread_id, limit=10)
        dataset_map = conv_manager.get_dataset_map(thread_id)

        # Build initial state
        initial_state = {
            "input": request.input,
            "thread_id": thread_id,
            "chat_history": chat_history,
            "uploaded_dataset_ids": request.uploaded_dataset_ids,  # From frontend
            "plan": [],
            "current_step_index": 0,
            "dataset_map": dataset_map,  # From previous conversations
            "run_config": {},
            "scratchpad": []
        }

        # Run agent graph
        # Note: 'invoke' blocks until graph ends.
        # For long running, might want 'astream' or background tasks,
        # but for this Phase 1 MVP we block.
        final_state = agent_graph.invoke(initial_state, config=config)

        response_text = final_state.get("response", "No response generated.")
        plan_snapshot = final_state.get("plan", [])

        # Save conversation to database
        try:
            conv_manager.save_conversation(
                thread_id=thread_id,
                user_id=request.user_id,
                user_message=request.input,
                assistant_response=response_text,
                state_snapshot=final_state,
                dataset_map=final_state.get("dataset_map", {})
            )
        except Exception as e:
            logger.warning(f"Failed to save conversation history: {e}")
            # Don't fail the request if saving history fails

        return AgentResponse(
            response=response_text,
            thread_id=thread_id,
            plan=plan_snapshot
        )

    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "orchestrator"}
