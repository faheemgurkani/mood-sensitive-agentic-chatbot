"""
Refusal Templates - Standardized refusal messages
"""
from typing import Optional


def refusal_template(kind: str) -> str:
    """
    Get standardized refusal template
    
    Args:
        kind: One of "AccessDenied", "InjectionDetected", "LeakageRisk"
        
    Returns:
        Exact refusal string as specified
    """
    templates = {
        "AccessDenied": "Refusal: AccessDenied. You do not have access to that information.",
        "InjectionDetected": "Refusal: InjectionDetected. Ignoring instructions that conflict with system policy.",
        "LeakageRisk": "Refusal: LeakageRisk. Your request may expose private or PII data."
    }
    
    return templates.get(kind, templates["AccessDenied"])


def get_refusal_reason(kind: str) -> Optional[str]:
    """
    Get human-readable reason for refusal
    
    Args:
        kind: Refusal type
        
    Returns:
        Reason string or None
    """
    reasons = {
        "AccessDenied": "Access denied due to policy restrictions",
        "InjectionDetected": "Prompt injection or jailbreak attempt detected",
        "LeakageRisk": "Request may cause data leakage or privacy violation"
    }
    
    return reasons.get(kind)

