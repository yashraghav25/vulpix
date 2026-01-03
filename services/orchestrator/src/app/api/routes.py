"""FastAPI Routes for Orchestrator"""
import uuid
import logging
from fastapi import APIRouter, HTTPException, Depends
from ..models.schemas import AgentRequest, AgentResponse
from ...agent.graph import create_agent_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["agent"])

# Initialize Graph (Singleton pattern for this simpler setup)
agent_graph = create_agent_graph()

@router.post("/chat", response_model=AgentResponse)
async def chat_endpoint(request: AgentRequest):
    """
    Interact with the Data Copilot Agent.
    """
    logger.info(f"Received request: {request.input}")
    
    # Config for persistence (thread_id)
    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    try:
        # Invoke Graph
        # Initial State
        initial_state = {
            "input": request.input,
            "chat_history": [], # In real app, load from DB
            "plan": [],
            "current_step_index": 0,
            "dataset_map": {},
            "run_config": {}, # Populate from request if allowed
            "scratchpad": []
        }
        
        # Run
        # Note: 'invoke' blocks until graph ends. 
        # For long running, might want 'astream' or background tasks, 
        # but for this Phase 1 MVP we block.
        final_state = agent_graph.invoke(initial_state, config=config)
        
        response_text = final_state.get("response", "No response generated.")
        plan_snapshot = final_state.get("plan", [])
        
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
