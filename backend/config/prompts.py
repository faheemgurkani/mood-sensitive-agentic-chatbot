"""
Prompt templates and tone mapping configuration
"""
from typing import Dict, Any


# Tone mapping based on detected emotions
TONE_MAPPINGS = {
    "sadness": {
        "tone_description": "gentle, validating, and supportive",
        "temperature": 0.4,
        "max_tokens": 160,
        "emoji_allowed": False,
        "verbosity": "concise",
        "style_hints": "Use empathetic language, acknowledge feelings, avoid toxic positivity"
    },
    "anger": {
        "tone_description": "calm, concise, and de-escalating",
        "temperature": 0.2,
        "max_tokens": 120,
        "emoji_allowed": False,
        "verbosity": "brief",
        "style_hints": "Avoid arguing, provide space, use neutral language"
    },
    "joy": {
        "tone_description": "warm, upbeat, and enthusiastic",
        "temperature": 0.7,
        "max_tokens": 220,
        "emoji_allowed": True,
        "verbosity": "expanded",
        "style_hints": "Match energy, celebrate with user, be encouraging"
    },
    "fear": {
        "tone_description": "reassuring, calm, and grounding",
        "temperature": 0.3,
        "max_tokens": 180,
        "emoji_allowed": False,
        "verbosity": "moderate",
        "style_hints": "Provide clear information, reduce uncertainty, be steady"
    },
    "anxiety": {
        "tone_description": "calm, structured, and reassuring",
        "temperature": 0.3,
        "max_tokens": 150,
        "emoji_allowed": False,
        "verbosity": "structured",
        "style_hints": "Break things down, provide clear steps, avoid overwhelming"
    },
    "neutral": {
        "tone_description": "balanced, informative, and clear",
        "temperature": 0.5,
        "max_tokens": 180,
        "emoji_allowed": False,
        "verbosity": "moderate",
        "style_hints": "Be clear and helpful, maintain professional warmth"
    },
    "surprise": {
        "tone_description": "engaging and curious",
        "temperature": 0.6,
        "max_tokens": 180,
        "emoji_allowed": True,
        "verbosity": "moderate",
        "style_hints": "Match curiosity, explore together"
    },
    "disgust": {
        "tone_description": "respectful and non-judgmental",
        "temperature": 0.4,
        "max_tokens": 150,
        "emoji_allowed": False,
        "verbosity": "concise",
        "style_hints": "Validate concerns without reinforcing negative framing"
    }
}


# Safety instructions for sensitive content
SAFETY_INSTRUCTIONS = """
CRITICAL SAFETY PROTOCOLS:
- If user expresses self-harm or suicidal ideation, provide crisis resources immediately
- Do NOT attempt therapy or medical advice
- Remain calm and supportive
- Acknowledge their feelings without judgment
- Provide appropriate hotline numbers and resources
- Keep responses brief and clear

Crisis Resources:
- National Suicide Prevention Lifeline: 988 (US)
- Crisis Text Line: Text HOME to 741741
- International Association for Suicide Prevention: https://www.iasp.info/resources/Crisis_Centres/
"""


RESOURCES = {
    "self_harm": {
        "message": "I'm concerned about what you've shared. Please reach out to someone who can help:",
        "contacts": [
            "National Suicide Prevention Lifeline: 988",
            "Crisis Text Line: Text HOME to 741741",
            "SAMHSA National Helpline: 1-800-662-4357"
        ]
    },
    "abuse": {
        "message": "If you're experiencing abuse, there are people who can help:",
        "contacts": [
            "National Domestic Violence Hotline: 1-800-799-7233",
            "RAINN National Sexual Assault Hotline: 1-800-656-4673"
        ]
    }
}


def build_system_prompt(
    tone_description: str,
    safety_mode: bool = False,
    evidence: str = "",
    conversation_summary: str = ""
) -> str:
    """Build the system prompt dynamically based on context"""
    
    base_prompt = f"""You are an empathetic conversational assistant designed to respond sensitively to user emotions.

TONE: {tone_description}

GUIDELINES:
- Respond naturally and conversationally
- Match the appropriate emotional tone
- Be concise but warm
- Acknowledge user's feelings when appropriate
- Avoid being overly clinical or robotic
- Use only the provided context snippets when available
- Never invent facts or information not in the provided context
"""
    
    if safety_mode:
        base_prompt += f"\n\n{SAFETY_INSTRUCTIONS}"
    
    if evidence:
        base_prompt += f"\n\nRELEVANT CONTEXT (use if helpful):\n{evidence}"
    
    if conversation_summary:
        base_prompt += f"\n\nCONVERSATION SUMMARY:\n{conversation_summary}"
    
    return base_prompt


def build_user_prompt(
    user_text: str,
    recent_messages: list = None
) -> str:
    """Build the user prompt with conversation history"""
    
    prompt = ""
    
    if recent_messages:
        prompt += "Recent conversation:\n"
        for msg in recent_messages[-6:]:  # Last 3 exchanges
            sender = msg.get("sender", "user")
            text = msg.get("text", "")
            prompt += f"{sender.capitalize()}: {text}\n"
        prompt += "\n"
    
    prompt += f"User: {user_text}"
    
    return prompt


def map_emotion_to_tone(emotion: str, confidence: float) -> Dict[str, Any]:
    """
    Map detected emotion to tone parameters
    
    Args:
        emotion: Detected emotion label
        confidence: Confidence score (0-1)
    
    Returns:
        Dictionary with tone configuration
    """
    # Default to neutral if emotion not recognized
    tone_config = TONE_MAPPINGS.get(emotion, TONE_MAPPINGS["neutral"])
    
    # Adjust based on confidence
    if confidence < 0.6:
        # Low confidence - lean toward neutral
        tone_config = TONE_MAPPINGS["neutral"].copy()
        tone_config["note"] = f"Low confidence ({confidence:.2f}) for {emotion}, using neutral tone"
    
    return tone_config


# Postprocessing patterns
SOFTENING_PHRASES = {
    "anger": ["I understand this is frustrating.", "Let's take this one step at a time."],
    "sadness": ["I hear you.", "It's okay to feel this way."],
    "fear": ["You're safe here.", "Let's work through this together."],
    "anxiety": ["Take a breath.", "We can handle this step by step."]
}


def get_softening_phrase(emotion: str) -> str:
    """Get an appropriate softening phrase for the emotion"""
    import random
    phrases = SOFTENING_PHRASES.get(emotion, [])
    return random.choice(phrases) if phrases else ""

