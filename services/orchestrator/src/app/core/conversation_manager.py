"""Conversation history management for Orchestrator - Fixed Persistence"""
import logging
from typing import Optional, Dict, List
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.db_models import Conversation

logger = logging.getLogger(__name__)


class ConversationManager:
    """
    Manage conversation history and state in database.
    
    Key fixes:
    - workflow_steps now persisted (cumulative across requests)
    - scratchpad now persisted (cumulative across requests)
    - state_snapshot properly merged, not replaced
    """

    def __init__(self, db: Session):
        self.db = db

    def get_conversation(self, thread_id: str) -> Optional[Conversation]:
        """Load conversation from database"""
        return self.db.query(Conversation).filter(
            Conversation.thread_id == thread_id
        ).first()

    def get_chat_history(self, thread_id: str, limit: int = 10) -> List[Dict]:
        """Get last N messages from conversation history"""
        conv = self.get_conversation(thread_id)
        if not conv or not conv.chat_messages:
            return []

        messages = conv.chat_messages[-limit:] if len(conv.chat_messages) > limit else conv.chat_messages
        return messages

    def get_state_snapshot(self, thread_id: str) -> Optional[Dict]:
        """Get previous state snapshot (datasets, artifacts, workflow_steps, scratchpad)"""
        conv = self.get_conversation(thread_id)
        if not conv or not conv.state_snapshot:
            return None
        return conv.state_snapshot

    def get_persistent_state(self, thread_id: str) -> Dict:
        """
        Get persistent parts of state to carry over between requests.
        
        Returns:
            datasets, artifacts, workflow_steps, scratchpad (cumulative)
        """
        snapshot = self.get_state_snapshot(thread_id)
        if not snapshot:
            return {
                "datasets": {},
                "artifacts": {},
                "workflow_steps": [],
                "scratchpad": []
            }
        
        return {
            "datasets": snapshot.get("datasets", {}),
            "artifacts": snapshot.get("artifacts", {}),
            "workflow_steps": snapshot.get("workflow_steps", []),
            "scratchpad": snapshot.get("scratchpad", [])
        }

    def save_conversation(
        self,
        thread_id: str,
        user_id: Optional[str],
        user_message: str,
        assistant_response: str,
        state_snapshot: Dict,
        is_chat_only: bool = False
    ):
        """
        Save conversation to database.
        
        Args:
            is_chat_only: If True, don't overwrite workflow state (just append messages)
        """
        conv = self.get_conversation(thread_id)

        if not conv:
            # Create new conversation
            conv = Conversation(
                thread_id=thread_id,
                user_id=user_id,
                chat_messages=[],
                state_snapshot={},
                preferences={}
            )
            self.db.add(conv)

        # Update user_id if provided
        if user_id:
            conv.user_id = user_id

        # Append messages
        if not conv.chat_messages:
            conv.chat_messages = []

        conv.chat_messages = conv.chat_messages + [
            {
                "role": "user",
                "content": user_message,
                "timestamp": datetime.utcnow().isoformat()
            },
            {
                "role": "assistant",
                "content": assistant_response,
                "timestamp": datetime.utcnow().isoformat()
            }
        ]

        # Update state snapshot
        if is_chat_only:
            # For chat-only, preserve existing state (don't overwrite with empty)
            pass
        else:
            # For tool execution, merge state properly
            existing = conv.state_snapshot or {}
            
            # Merge datasets (keep old + add new)
            merged_datasets = {**existing.get("datasets", {}), **state_snapshot.get("datasets", {})}
            
            # Merge artifacts (keep old + add new)
            merged_artifacts = {**existing.get("artifacts", {}), **state_snapshot.get("artifacts", {})}
            
            # Append workflow_steps (cumulative history)
            existing_steps = existing.get("workflow_steps", [])
            new_steps = state_snapshot.get("workflow_steps", [])
            # Create copies to avoid mutating original state
            # Renumber new steps to continue from existing
            next_step_id = max([s.get("step_id", 0) for s in existing_steps], default=0) + 1
            renumbered_new_steps = []
            for i, step in enumerate(new_steps):
                step_copy = step.copy()
                step_copy["step_id"] = next_step_id + i
                renumbered_new_steps.append(step_copy)
            merged_workflow = existing_steps + renumbered_new_steps
            
            # Append scratchpad (cumulative log)
            existing_scratchpad = existing.get("scratchpad", [])
            new_scratchpad = state_snapshot.get("scratchpad", [])
            merged_scratchpad = existing_scratchpad + new_scratchpad
            # Keep last 50 entries to prevent bloat
            merged_scratchpad = merged_scratchpad[-50:]
            
            conv.state_snapshot = {
                **state_snapshot,
                "datasets": merged_datasets,
                "artifacts": merged_artifacts,
                "workflow_steps": merged_workflow,
                "scratchpad": merged_scratchpad
            }

        conv.updated_at = datetime.utcnow()

        try:
            self.db.commit()
            self.db.refresh(conv)
            logger.info(f"Saved conversation for thread {thread_id} (chat_only={is_chat_only})")
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to save conversation: {e}")
            raise
