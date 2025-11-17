"""
SNP Client - Wrapper for SNP cognitive space analysis
Similar to emotion_client for consistent integration
"""
import logging
from typing import Dict, Optional
from services.snp_service import get_snp_service, SNPService

logger = logging.getLogger(__name__)


class SNPClient:
    """Client for SNP-Universal-Embedding cognitive analysis"""
    
    def __init__(self):
        self._service: Optional[SNPService] = None
        self._enabled = True
        logger.info("SNP client initialized")
    
    def _ensure_service(self):
        """Ensure SNP service is available"""
        if self._service is None:
            try:
                self._service = get_snp_service()
            except Exception as e:
                logger.error(f"Failed to initialize SNP service: {e}")
                self._enabled = False
    
    async def analyze(self, text: str, hypothesis: Optional[str] = None) -> Dict:
        """
        Analyze text using SNP cognitive space model
        
        Args:
            text: The text to analyze (premise)
            hypothesis: Optional hypothesis for comparison
        
        Returns:
            {
                "reasoning_score": float,
                "cognitive_dimensions": {
                    "affective_polarity": float,
                    "cognitive_dissonance": float,
                    "moral_alignment": float,
                    "temporal_reflection": float,
                    "causal_intention": float,
                    "self_projection": float
                },
                "interpretable_vector": List[float],
                "premise": str,
                "hypothesis": str,
                "fallback": bool (optional)
            }
        """
        if not self._enabled:
            return self._fallback_analysis(text, hypothesis)
        
        try:
            self._ensure_service()
            if self._service is None:
                return self._fallback_analysis(text, hypothesis)
            
            result = await self._service.analyze(text, hypothesis)
            logger.info(f"SNP analysis complete - Reasoning score: {result.get('reasoning_score', 0.0):.3f}")
            return result
        
        except Exception as e:
            logger.error(f"SNP analysis error: {e}")
            return self._fallback_analysis(text, hypothesis)
    
    async def analyze_single(self, text: str) -> Dict:
        """Analyze single text without hypothesis"""
        return await self.analyze(text, None)
    
    async def detect_dissonance(self, text: str) -> Dict:
        """Detect emotional dissonance in text"""
        if not self._enabled:
            return {
                "dissonance_score": 0.0,
                "has_dissonance": False,
                "interpretation": "SNP service unavailable",
                "full_analysis": self._fallback_analysis(text, None)
            }
        
        try:
            self._ensure_service()
            if self._service is None:
                return {
                    "dissonance_score": 0.0,
                    "has_dissonance": False,
                    "interpretation": "SNP service unavailable",
                    "full_analysis": self._fallback_analysis(text, None)
                }
            
            return await self._service.detect_emotional_dissonance(text)
        
        except Exception as e:
            logger.error(f"SNP dissonance detection error: {e}")
            return {
                "dissonance_score": 0.0,
                "has_dissonance": False,
                "interpretation": f"Error: {str(e)}",
                "full_analysis": self._fallback_analysis(text, None)
            }
    
    def _fallback_analysis(self, text: str, hypothesis: Optional[str]) -> Dict:
        """Return neutral analysis when SNP is unavailable"""
        return {
            "reasoning_score": 0.5,
            "cognitive_dimensions": {
                "affective_polarity": 0.0,
                "cognitive_dissonance": 0.0,
                "moral_alignment": 0.0,
                "temporal_reflection": 0.0,
                "causal_intention": 0.0,
                "self_projection": 0.0
            },
            "interpretable_vector": [0.0] * 6,
            "premise": text,
            "hypothesis": hypothesis or "Neutral comparison",
            "fallback": True
        }
    
    async def health_check(self) -> bool:
        """Check if SNP service is healthy"""
        try:
            self._ensure_service()
            return self._service is not None and self._enabled
        except:
            return False


# Global instance
snp_client = SNPClient()

