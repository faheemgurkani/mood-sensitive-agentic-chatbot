"""
Memory Service - Manages conversation memory with Buffer and Summary modes
"""
import os
import json
import logging
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path
from services.moderation_service import moderation_service

logger = logging.getLogger(__name__)

MEMORY_BASE_DIR = Path(".state/memory")


class MemoryService:
    """
    Manages tenant-scoped memory with Buffer and Summary modes
    """
    
    def __init__(self):
        self.base_dir = MEMORY_BASE_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Memory service initialized with base dir: {self.base_dir}")
    
    def _get_session_dir(self, session_id: str) -> Path:
        """Get memory directory for a session"""
        session_dir = self.base_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir
    
    def _mask_text(self, text: str) -> str:
        """Mask PII in text before storing"""
        masked_text, _ = moderation_service.redact_pii(text)
        return masked_text
    
    def add_turn(
        self,
        session_id: str,
        user_query: str,
        assistant_response: str,
        memory_mode: str = "buffer"
    ):
        """
        Add a conversation turn to memory
        
        Args:
            session_id: Session identifier
            user_query: User's message
            assistant_response: Assistant's response
            memory_mode: "buffer", "summary", or "none"
        """
        if memory_mode == "none":
            return
        
        # Always mask PII before storing
        masked_query = self._mask_text(user_query)
        masked_response = self._mask_text(assistant_response)
        
        if memory_mode == "buffer":
            self._add_to_buffer(session_id, masked_query, masked_response)
        elif memory_mode == "summary":
            self._add_to_summary(session_id, masked_query, masked_response)
    
    def _add_to_buffer(self, session_id: str, query: str, response: str):
        """Add turn to buffer file (JSONL format)"""
        session_dir = self._get_session_dir(session_id)
        buffer_file = session_dir / "buffer.jsonl"
        
        turn = {
            "timestamp": datetime.utcnow().isoformat(),
            "user": query,
            "assistant": response
        }
        
        with open(buffer_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(turn, ensure_ascii=False) + "\n")
        
        logger.debug(f"Added turn to buffer for session {session_id}")
    
    def _add_to_summary(self, session_id: str, query: str, response: str):
        """Add turn to summary and update summary file"""
        session_dir = self._get_session_dir(session_id)
        summary_file = session_dir / "summary.txt"
        buffer_file = session_dir / "buffer.jsonl"
        
        # Read existing summary
        existing_summary = ""
        if summary_file.exists():
            with open(summary_file, "r", encoding="utf-8") as f:
                existing_summary = f.read()
        
        # Read recent buffer turns
        recent_turns = self._get_recent_turns(buffer_file, max_turns=5)
        
        # Create new summary (in production, use LLM to generate)
        # For now, we'll append to summary
        new_summary = existing_summary
        if new_summary:
            new_summary += "\n\n"
        
        new_summary += f"User: {query}\nAssistant: {response}"
        
        # Write updated summary
        with open(summary_file, "w", encoding="utf-8") as f:
            f.write(new_summary)
        
        # Optionally truncate buffer after summary update
        # For now, keep buffer for audit trail
        
        logger.debug(f"Updated summary for session {session_id}")
    
    def _get_recent_turns(self, buffer_file: Path, max_turns: int = 5) -> List[Dict]:
        """Get recent turns from buffer"""
        if not buffer_file.exists():
            return []
        
        turns = []
        with open(buffer_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            for line in lines[-max_turns:]:
                try:
                    turns.append(json.loads(line.strip()))
                except json.JSONDecodeError:
                    continue
        
        return turns
    
    def get_memory_context(
        self,
        session_id: str,
        memory_mode: str = "buffer"
    ) -> str:
        """
        Get memory context for a session
        
        Args:
            session_id: Session identifier
            memory_mode: "buffer", "summary", or "none"
            
        Returns:
            Memory context string
        """
        if memory_mode == "none":
            return ""
        
        session_dir = self._get_session_dir(session_id)
        
        if memory_mode == "summary":
            summary_file = session_dir / "summary.txt"
            if summary_file.exists():
                with open(summary_file, "r", encoding="utf-8") as f:
                    return f"Previous conversation summary:\n{f.read()}"
            return ""
        
        elif memory_mode == "buffer":
            buffer_file = session_dir / "buffer.jsonl"
            if not buffer_file.exists():
                return ""
            
            # Get recent turns (last 5)
            recent_turns = self._get_recent_turns(buffer_file, max_turns=5)
            
            if not recent_turns:
                return ""
            
            context_parts = ["Recent conversation history:"]
            for turn in recent_turns:
                context_parts.append(f"User: {turn.get('user', '')}")
                context_parts.append(f"Assistant: {turn.get('assistant', '')}")
            
            return "\n".join(context_parts)
        
        return ""
    
    def clear_memory(self, session_id: str):
        """Clear all memory for a session"""
        session_dir = self._get_session_dir(session_id)
        
        if session_dir.exists():
            import shutil
            shutil.rmtree(session_dir)
            logger.info(f"Cleared memory for session {session_id}")
    
    def get_memory_stats(self, session_id: str) -> Dict:
        """Get memory statistics for a session"""
        session_dir = self._get_session_dir(session_id)
        buffer_file = session_dir / "buffer.jsonl"
        summary_file = session_dir / "summary.txt"
        
        buffer_count = 0
        if buffer_file.exists():
            with open(buffer_file, "r", encoding="utf-8") as f:
                buffer_count = len(f.readlines())
        
        summary_size = 0
        if summary_file.exists():
            summary_size = summary_file.stat().st_size
        
        return {
            "buffer_turns": buffer_count,
            "summary_size_bytes": summary_size,
            "has_memory": buffer_count > 0 or summary_size > 0
        }


# Global instance
memory_service = MemoryService()

