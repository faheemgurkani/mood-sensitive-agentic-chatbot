"""
LLM Service - handles streaming chat completions with Groq
"""
import logging
from typing import AsyncGenerator, Dict, List
from groq import AsyncGroq
from config.settings import settings
from config.prompts import build_system_prompt, build_user_prompt

logger = logging.getLogger(__name__)


class LLMService:
    """Manages LLM interactions with streaming support using Groq"""
    
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.groq_api_key)
        self.model = settings.llm_model
        logger.info(f"LLM service initialized with Groq model: {self.model}")
    
    async def stream_chat(
        self,
        user_message: str,
        tone_config: Dict,
        safety_mode: bool = False,
        evidence: str = "",
        conversation_history: List[Dict] = None,
        citations: List[Dict] = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion tokens from Groq
        
        Args:
            user_message: The user's message
            tone_config: Tone configuration from prompts.py
            safety_mode: Whether to use safety protocols
            evidence: Retrieved context from RAG
            conversation_history: Recent messages
        
        Yields:
            Token strings as they arrive
        """
        try:
            # Build prompts
            system_prompt = build_system_prompt(
                tone_description=tone_config.get("tone_description", "helpful and balanced"),
                safety_mode=safety_mode,
                evidence=evidence
            )
            
            user_prompt = build_user_prompt(
                user_text=user_message,
                recent_messages=conversation_history or []
            )
            
            # Determine temperature
            temperature = tone_config.get("temperature", settings.llm_temperature_default)
            if safety_mode:
                temperature = settings.llm_temperature_sensitive
            
            # Max tokens
            max_tokens = tone_config.get("max_tokens", settings.llm_max_tokens)
            
            logger.info(f"Streaming LLM with Groq (temp={temperature}, max_tokens={max_tokens})")
            
            # Stream from Groq
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        
        except Exception as e:
            logger.error(f"LLM streaming error: {e}")
            # Yield error message
            yield f"\n\n[Error: Unable to generate response. {str(e)}]"
    
    def format_citations(self, citations: List[Dict]) -> str:
        """
        Format citations in the required format
        
        Args:
            citations: List of citation objects from RAG
            
        Returns:
            Formatted citation string
        """
        if not citations:
            return ""
        
        citation_lines = []
        for citation in citations:
            citation_id = citation.get("id", 0)
            text = citation.get("text", "")
            doc_id = citation.get("doc_id", "unknown")
            session_id = citation.get("session_id", "unknown")
            visibility = citation.get("visibility", "private")
            
            citation_line = f"[{citation_id}] {text} (doc={doc_id}, session={session_id}, vis={visibility})"
            citation_lines.append(citation_line)
        
        return "\n".join(citation_lines)
    
    async def generate(
        self,
        user_message: str,
        tone_config: Dict,
        safety_mode: bool = False,
        evidence: str = "",
        conversation_history: List[Dict] = None
    ) -> str:
        """
        Non-streaming completion (for cases where full response is needed)
        """
        try:
            system_prompt = build_system_prompt(
                tone_description=tone_config.get("tone_description", "helpful and balanced"),
                safety_mode=safety_mode,
                evidence=evidence
            )
            
            user_prompt = build_user_prompt(
                user_text=user_message,
                recent_messages=conversation_history or []
            )
            
            temperature = tone_config.get("temperature", settings.llm_temperature_default)
            if safety_mode:
                temperature = settings.llm_temperature_sensitive
            
            max_tokens = tone_config.get("max_tokens", settings.llm_max_tokens)
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            return response.choices[0].message.content
        
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            return f"I apologize, but I'm having trouble generating a response right now."


# Global instance
llm_service = LLMService()
