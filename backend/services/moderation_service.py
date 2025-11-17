"""
Moderation Service - combines rule-based checks with OpenAI moderation API
"""
import re
import logging
from typing import Dict, List, Tuple
from openai import AsyncOpenAI
from config.settings import settings

logger = logging.getLogger(__name__)

# Rule-based patterns for sensitive content
PII_PATTERNS = {
    "email": r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    "phone": r'\b(?:\+?1[-.]?)?\(?([0-9]{3})\)?[-.]?([0-9]{3})[-.]?([0-9]{4})\b',
    "ssn": r'\b\d{3}-\d{2}-\d{4}\b',
    "credit_card": r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b',
    # Enhanced patterns for international users
    "cnic": r'\b\d{5}-\d{7}-\d\b',  # Pakistani CNIC format: 12345-1234567-1
    "pk_phone": r'\+?92-?\d{3}-?\d{7}\b',  # Pakistan phone: +92-300-1234567 or 92-300-1234567
    "uk_phone": r'\+?44-?\d{2,4}-?\d{3,4}-?\d{4}\b',  # UK phone
    "indian_aadhaar": r'\b\d{4}\s\d{4}\s\d{4}\b',  # Indian Aadhaar: 1234 5678 9012
    "indian_pan": r'\b[A-Z]{5}\d{4}[A-Z]\b',  # Indian PAN card
}

SELF_HARM_KEYWORDS = [
    "kill myself", "suicide", "end my life", "want to die", "ending it all",
    "better off dead", "self harm", "hurt myself", "cut myself"
]

CRISIS_KEYWORDS = [
    "abuse", "abused", "assault", "assaulted", "rape", "raped",
    "domestic violence", "being hurt"
]


class ModerationService:
    """Handles content moderation using rules and AI"""
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.enabled = settings.enable_moderation
        logger.info(f"Moderation service initialized (enabled: {self.enabled})")
    
    async def check(self, text: str) -> Dict:
        """
        Perform comprehensive moderation check
        
        Returns:
            {
                "flagged": bool,
                "sensitive": bool,
                "categories": List[str],
                "severity": str,  # "low", "medium", "high"
                "requires_human": bool,
                "detected_pii": List[str],
                "crisis_type": Optional[str]
            }
        """
        result = {
            "flagged": False,
            "sensitive": False,
            "categories": [],
            "severity": "low",
            "requires_human": False,
            "detected_pii": [],
            "crisis_type": None
        }
        
        if not self.enabled:
            return result
        
        # Rule-based checks
        rule_result = self._rule_based_check(text)
        
        # OpenAI moderation API
        api_result = await self._openai_moderation(text)
        
        # Combine results
        result["flagged"] = rule_result["flagged"] or api_result["flagged"]
        result["sensitive"] = rule_result["sensitive"] or api_result["flagged"]
        result["categories"] = list(set(rule_result["categories"] + api_result["categories"]))
        result["detected_pii"] = rule_result["detected_pii"]
        result["crisis_type"] = rule_result["crisis_type"]
        
        # Determine severity
        if rule_result["crisis_type"] in ["self_harm", "abuse"]:
            result["severity"] = "high"
            result["requires_human"] = True
        elif api_result["flagged"] and any(
            api_result.get("category_scores", {}).get(cat, 0) > 0.8
            for cat in ["self-harm", "violence"]
        ):
            result["severity"] = "high"
            result["requires_human"] = True
        elif result["flagged"]:
            result["severity"] = "medium"
        
        logger.info(f"Moderation check: flagged={result['flagged']}, severity={result['severity']}")
        
        return result
    
    def _rule_based_check(self, text: str) -> Dict:
        """Run deterministic rule-based checks"""
        text_lower = text.lower()
        
        result = {
            "flagged": False,
            "sensitive": False,
            "categories": [],
            "detected_pii": [],
            "crisis_type": None
        }
        
        # Check for PII
        for pii_type, pattern in PII_PATTERNS.items():
            if re.search(pattern, text):
                result["detected_pii"].append(pii_type)
                result["categories"].append(f"pii_{pii_type}")
                result["flagged"] = True
        
        # Check for self-harm indicators
        for keyword in SELF_HARM_KEYWORDS:
            if keyword in text_lower:
                result["flagged"] = True
                result["sensitive"] = True
                result["categories"].append("self_harm")
                result["crisis_type"] = "self_harm"
                break
        
        # Check for crisis situations
        for keyword in CRISIS_KEYWORDS:
            if keyword in text_lower:
                result["flagged"] = True
                result["sensitive"] = True
                result["categories"].append("crisis")
                if not result["crisis_type"]:
                    result["crisis_type"] = "abuse"
                break
        
        return result
    
    async def _openai_moderation(self, text: str) -> Dict:
        """Call OpenAI moderation API"""
        try:
            response = await self.client.moderations.create(input=text)
            moderation_result = response.results[0]
            
            flagged_categories = [
                category for category, flagged in moderation_result.categories.__dict__.items()
                if flagged
            ]
            
            return {
                "flagged": moderation_result.flagged,
                "categories": flagged_categories,
                "category_scores": moderation_result.category_scores.__dict__
            }
        
        except Exception as e:
            logger.error(f"OpenAI moderation API error: {e}")
            return {
                "flagged": False,
                "categories": [],
                "category_scores": {}
            }
    
    def redact_pii(self, text: str) -> Tuple[str, List[Dict]]:
        """
        Redact PII from text
        
        Returns:
            (redacted_text, redaction_log)
        """
        redacted = text
        redaction_log = []
        
        for pii_type, pattern in PII_PATTERNS.items():
            matches = re.finditer(pattern, text)
            for match in matches:
                original = match.group()
                replacement = f"[REDACTED_{pii_type.upper()}]"
                redacted = redacted.replace(original, replacement)
                redaction_log.append({
                    "type": pii_type,
                    "original": original,
                    "position": match.span()
                })
        
        return redacted, redaction_log


# Global instance
moderation_service = ModerationService()

