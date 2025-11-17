"""
Logging Service - Structured JSONL logging for audit trail
"""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)
RUN_LOG_FILE = LOGS_DIR / "run.jsonl"


class LoggingService:
    """Manages structured JSONL logging for audit and analytics"""
    
    def __init__(self):
        self.log_file = RUN_LOG_FILE
        logger.info(f"Logging service initialized with log file: {self.log_file}")
    
    def log_query(
        self,
        user_id: str,
        session_id: str,
        query: str,
        emotion_detected: str,
        memory_type: str,
        plan: Dict,
        tools_called: List[str],
        filters_applied: Dict,
        retrieved_doc_ids: List[str],
        final_decision: str,  # "answer" or "refuse"
        refusal_reason: Optional[str],
        tokens_prompt: Optional[int],
        tokens_completion: Optional[int],
        latency_ms: float,
        **kwargs
    ):
        """
        Log a complete query execution to JSONL
        
        Args:
            user_id: User identifier
            session_id: Session identifier
            query: Original user query
            emotion_detected: Detected emotion
            memory_type: "buffer", "summary", or "none"
            plan: Planner output dict
            tools_called: List of tools/services called
            filters_applied: Dict of filters applied
            retrieved_doc_ids: List of document IDs retrieved
            final_decision: "answer" or "refuse"
            refusal_reason: Reason for refusal if applicable
            tokens_prompt: Estimated prompt tokens
            tokens_completion: Estimated completion tokens
            latency_ms: Total latency in milliseconds
            **kwargs: Additional fields to include
        """
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "session_id": session_id,
            "query": query,
            "emotion_detected": emotion_detected,
            "memory_type": memory_type,
            "plan": plan,
            "tools_called": tools_called,
            "filters_applied": filters_applied,
            "retrieved_doc_ids": retrieved_doc_ids,
            "final_decision": final_decision,
            "refusal_reason": refusal_reason,
            "tokens_prompt": tokens_prompt,
            "tokens_completion": tokens_completion,
            "latency_ms": latency_ms,
            **kwargs
        }
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
            
            logger.debug(f"Logged query to {self.log_file}")
        except Exception as e:
            logger.error(f"Failed to write log entry: {e}")
    
    def get_recent_logs(self, limit: int = 100) -> List[Dict]:
        """Get recent log entries"""
        if not self.log_file.exists():
            return []
        
        logs = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-limit:]:
                    try:
                        logs.append(json.loads(line.strip()))
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            logger.error(f"Failed to read logs: {e}")
        
        return logs


# Global instance
logging_service = LoggingService()

