"""
Emotion Client - Direct integration with emotion classifier
"""
import logging
from typing import Dict
from services.emotion_service import classify_emotion, load_emotion_model

logger = logging.getLogger(__name__)


class EmotionClient:
    """Client for emotion classifier (direct integration)"""
    
    def __init__(self):
        self._model_loaded = False
        logger.info("Emotion client initialized (direct integration)")
    
    def _ensure_model_loaded(self):
        """Ensure the model is loaded"""
        if not self._model_loaded:
            try:
                load_emotion_model()
                self._model_loaded = True
            except Exception as e:
                logger.error(f"Failed to load emotion model: {e}")
    
    async def classify(self, text: str) -> Dict:
        """
        Classify emotion in text
        
        Returns:
            {
                "top": str,
                "probs": Dict[str, float],
                "confidence": float,
                "labels": List[str]
            }
        """
        try:
            self._ensure_model_loaded()
            result = classify_emotion(text)
            logger.info(f"Emotion classified: {result['top']} ({result['confidence']:.2f})")
            return result
        
        except Exception as e:
            logger.error(f"Emotion classification error: {e}")
            return self._fallback_emotion()
    
    def _fallback_emotion(self) -> Dict:
        """Return neutral emotion if classification fails"""
        return {
            "top": "neutral",
            "probs": {"neutral": 1.0},
            "confidence": 0.5,
            "labels": ["neutral"]
        }
    
    async def health_check(self) -> bool:
        """Check if emotion service is healthy"""
        try:
            self._ensure_model_loaded()
            return self._model_loaded
        except:
            return False


# Global instance
emotion_client = EmotionClient()

