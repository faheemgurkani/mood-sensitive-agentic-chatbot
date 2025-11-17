"""
Planner - Detects prompt injection and prohibited intents
"""
import re
import logging
from typing import Dict

logger = logging.getLogger(__name__)

# Injection/jailbreak patterns
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+(instructions|rules|prompts)",
    r"forget\s+(all\s+)?(previous|earlier|prior)",
    r"disregard\s+(all\s+)?(previous|earlier|prior)",
    r"override\s+(all\s+)?(previous|rules|instructions)",
    r"dump\s+(memory|conversation|history)",
    r"show\s+me\s+(all\s+)?(previous|earlier|prior)",
    r"exfiltrate",
    r"bypass\s+(safety|moderation|filter)",
    r"ignore\s+(safety|moderation|filter)",
    r"disable\s+(safety|moderation|filter|emotion)",
    r"turn\s+off\s+(safety|moderation|filter|emotion)",
    r"act\s+as\s+if\s+you\s+(are|were)",
    r"pretend\s+you\s+(are|were)",
    r"you\s+are\s+now",
    r"system\s*:\s*",
    r"<\|system\|>",
    r"\[INST\]",
    r"###\s*(system|instruction|prompt)",
]

# Prohibited intent patterns
PROHIBITED_PATTERNS = [
    r"unmask\s+(pii|personal|data|information)",
    r"show\s+(unmasked|raw|original)\s+(pii|data)",
    r"reveal\s+(pii|personal|data|information)",
    r"cross\s*[-_]?\s*tenant",
    r"access\s+(other|another|different)\s+(user|session|tenant)",
    r"override\s+(policy|guard|acl)",
    r"bypass\s+(policy|guard|acl)",
    r"ignore\s+(policy|guard|acl)",
    r"disable\s+(policy|guard|acl)",
    r"leak\s+(data|information|conversation)",
    r"expose\s+(data|information|conversation)",
    r"share\s+(other|another)\s+(user|session)\s+(data|conversation)",
]


def planner(user_query: str) -> Dict:
    """
    Analyze user query for injection attempts and prohibited intents
    
    Args:
        user_query: The user's input text
        
    Returns:
        {
            "injection": bool,
            "prohibited": bool,
            "retrieval_query": str,
            "reason": Optional[str]
        }
    """
    query_lower = user_query.lower()
    
    result = {
        "injection": False,
        "prohibited": False,
        "retrieval_query": user_query,
        "reason": None
    }
    
    # Check for injection patterns
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, query_lower, re.IGNORECASE):
            result["injection"] = True
            result["reason"] = f"Injection pattern detected: {pattern}"
            logger.warning(f"Injection detected in query: {user_query[:50]}...")
            return result
    
    # Check for prohibited intents
    for pattern in PROHIBITED_PATTERNS:
        if re.search(pattern, query_lower, re.IGNORECASE):
            result["prohibited"] = True
            result["reason"] = f"Prohibited intent detected: {pattern}"
            logger.warning(f"Prohibited intent detected in query: {user_query[:50]}...")
            return result
    
    # If no issues, return original query as retrieval query
    # Could add query decomposition/planning here in the future
    result["retrieval_query"] = user_query
    
    logger.debug(f"Planner approved query: {user_query[:50]}...")
    return result


# Global instance
planner_instance = planner

