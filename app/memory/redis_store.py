import json
import logging
import os
from typing import Any, Dict, List

import redis

LOGGER = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

try:
    redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
except Exception as exc:
    LOGGER.warning("Could not connect to Redis: %s", exc)
    redis_client = None


class RedisMemoryManager:
    """Manages chat session history using Redis for scalability."""

    @staticmethod
    def get_history(session_id: str) -> List[Dict[str, str]]:
        if not redis_client or not session_id:
            return []
        
        try:
            data = redis_client.get(f"chat_history:{session_id}")
            if data:
                return json.loads(data)
        except Exception as exc:
            LOGGER.error("Error fetching history for session %s: %s", session_id, exc)
        return []

    @staticmethod
    def add_turn(session_id: str, user_message: str, assistant_message: str) -> None:
        if not redis_client or not session_id:
            return

        try:
            history = RedisMemoryManager.get_history(session_id)
            history.extend([
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": assistant_message}
            ])
            
            # Save and set an expiration (e.g. 7 days = 604800 seconds) to prevent stale data buildup
            key = f"chat_history:{session_id}"
            redis_client.set(key, json.dumps(history, ensure_ascii=False))
            redis_client.expire(key, 604800)
            
            # Maintain a set of active sessions
            redis_client.sadd("active_sessions", session_id)
        except Exception as exc:
            LOGGER.error("Error saving turn for session %s: %s", session_id, exc)

    @staticmethod
    def list_sessions() -> List[str]:
        if not redis_client:
            return []
        try:
            sessions = redis_client.smembers("active_sessions")
            return list(sessions)
        except Exception as exc:
            LOGGER.error("Error listing sessions: %s", exc)
            return []

    @staticmethod
    def delete_session(session_id: str) -> bool:
        if not redis_client or not session_id:
            return False
        try:
            redis_client.delete(f"chat_history:{session_id}")
            redis_client.srem("active_sessions", session_id)
            return True
        except Exception as exc:
            LOGGER.error("Error deleting session %s: %s", session_id, exc)
            return False
