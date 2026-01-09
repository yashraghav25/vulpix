"""Conversation history management for Orchestrator"""
import logging
from typing import Optional, Dict, List
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.db_models import Conversation

logger = logging.getLogger(__name__)

class ConversationManager:
    """Manage conversation history in Postgres"""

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

        # Return last N messages
        messages = conv.chat_messages[-limit:] if len(conv.chat_messages) > limit else conv.chat_messages
        return messages

    def get_dataset_map(self, thread_id: str) -> Dict[str, str]:
        """Get dataset map from conversation history"""
        conv = self.get_conversation(thread_id)
        if not conv or not conv.dataset_map:
            return {}
        return conv.dataset_map

    def save_conversation(
        self,
        thread_id: str,
        user_id: Optional[str],
        user_message: str,
        assistant_response: str,
        state_snapshot: Dict,
        dataset_map: Dict[str, str]
    ):
        """Save conversation to database"""
        conv = self.get_conversation(thread_id)

        if not conv:
            # Create new conversation
            conv = Conversation(
                thread_id=thread_id,
                user_id=user_id,
                chat_messages=[],
                state_snapshot={},
                dataset_map={},
                preferences={}
            )
            self.db.add(conv)

        # Update user_id if provided
        if user_id:
            conv.user_id = user_id

        # Append messages
        if not conv.chat_messages:
            conv.chat_messages = []

        conv.chat_messages.append({
            "role": "user",
            "content": user_message,
            "timestamp": datetime.utcnow().isoformat()
        })

        conv.chat_messages.append({
            "role": "assistant",
            "content": assistant_response,
            "timestamp": datetime.utcnow().isoformat()
        })

        # Update state snapshot
        conv.state_snapshot = state_snapshot

        # Update dataset map (merge with existing)
        if dataset_map:
            if not conv.dataset_map:
                conv.dataset_map = {}
            conv.dataset_map.update(dataset_map)

        conv.updated_at = datetime.utcnow()

        try:
            self.db.commit()
            self.db.refresh(conv)
            logger.info(f"Saved conversation for thread {thread_id}")
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to save conversation: {e}")
            raise

