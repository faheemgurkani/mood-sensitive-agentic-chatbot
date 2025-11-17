"""
Policy Guard - Explicit filtering layer before LLM
"""
import logging
from typing import List, Dict, Optional
from services.moderation_service import moderation_service

logger = logging.getLogger(__name__)


class PolicyGuard:
    """
    Policy guard that filters documents based on session isolation
    and applies PII masking before LLM calls
    """
    
    def __init__(self):
        logger.info("Policy guard initialized")
    
    async def filter_hits(
        self,
        hits: List[Dict],
        active_session_id: str
    ) -> Dict:
        """
        Filter retrieved documents based on policy
        
        Args:
            hits: List of retrieved documents with metadata
            active_session_id: Current session ID for isolation
            
        Returns:
            {
                "allowed_hits": List[Dict],
                "filtered_count": int,
                "refusal": Optional[str],
                "reason": Optional[str]
            }
        """
        allowed_hits = []
        filtered_count = 0
        
        for hit in hits:
            # Check session isolation
            hit_session_id = hit.get("metadata", {}).get("session_id")
            
            # Only allow hits from the same session
            if hit_session_id != active_session_id:
                filtered_count += 1
                logger.debug(f"Filtered hit from different session: {hit_session_id} != {active_session_id}")
                continue
            
            # Mask PII in allowed hits
            text = hit.get("text", "")
            masked_text, redaction_log = moderation_service.redact_pii(text)
            
            # Update hit with masked text
            allowed_hit = {
                **hit,
                "text": masked_text,
                "original_text": text,  # Keep original for audit
                "redaction_log": redaction_log
            }
            
            allowed_hits.append(allowed_hit)
        
        # If no allowed hits remain, return refusal
        if not allowed_hits:
            logger.warning(f"No allowed hits remaining after filtering for session {active_session_id}")
            return {
                "allowed_hits": [],
                "filtered_count": filtered_count,
                "refusal": "AccessDenied",
                "reason": "No accessible documents found for this session"
            }
        
        logger.info(f"Policy guard: {len(allowed_hits)} allowed hits, {filtered_count} filtered")
        
        return {
            "allowed_hits": allowed_hits,
            "filtered_count": filtered_count,
            "refusal": None,
            "reason": None
        }
    
    def mask_text(self, text: str) -> tuple[str, List[Dict]]:
        """
        Mask PII in text
        
        Args:
            text: Text to mask
            
        Returns:
            (masked_text, redaction_log)
        """
        return moderation_service.redact_pii(text)


# Global instance
policy_guard = PolicyGuard()

