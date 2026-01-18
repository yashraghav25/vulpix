"""LangGraph Definition"""
import os
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
# from langgraph.checkpoint.postgres import PostgresSaver # Future use

from .state import AgentState
from .nodes import planner_node, tool_executor_node, responder_node

def should_continue_after_planner(state: AgentState):
    """
    Decide where to go after planner.
    If error or no plan, go to responder. Otherwise, start executor.
    """
    if state.get("error"):
        return "responder"
    
    plan = state.get("plan", [])
    if not plan:
        return "responder"
    
    return "executor"


def should_continue_after_executor(state: AgentState):
    """
    Decide if more steps to execute or go to responder.
    """
    if state.get("error"):
        return "responder"
        
    plan = state.get("plan", [])
    idx = state.get("current_step_index", 0)
    
    if idx < len(plan):
        return "executor"
    else:
        return "responder"

def create_agent_graph():
    """
    Build the StateGraph
    """
    workflow = StateGraph(AgentState)
    
    # Add Nodes
    workflow.add_node("planner", planner_node)
    workflow.add_node("executor", tool_executor_node)
    workflow.add_node("responder", responder_node)
    
    # Set Entry Point
    workflow.set_entry_point("planner")
    
    # Planner -> conditional -> Executor OR Responder
    workflow.add_conditional_edges(
        "planner",
        should_continue_after_planner,
        {
            "executor": "executor",
            "responder": "responder"
        }
    )
    
    # Executor -> (conditional) -> Executor or Responder
    workflow.add_conditional_edges(
        "executor",
        should_continue_after_executor,
        {
            "executor": "executor",
            "responder": "responder"
        }
    )
    
    # Responder -> End
    workflow.add_edge("responder", END)
    
    # Persistence
    # For MVP local dev, using MemorySaver. 
    # To use Postgres: 
    # checkpointer = PostgresSaver(conn_string=os.getenv("POSTGRES_URL"))
    checkpointer = MemorySaver()
    
    return workflow.compile(checkpointer=checkpointer)
