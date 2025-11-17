"""
Emotion Classifier Service (Integrated)
Uses DistilBERT fine-tuned on GoEmotions dataset
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from transformers import AutoTokenizer, AutoModelForSequenceClassification, pipeline
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Model configuration
MODEL_NAME = "joeddav/distilbert-base-uncased-go-emotions-student"

# Global model instances
_tokenizer = None
_model = None
_classifier = None


class EmotionRequest(BaseModel):
    text: str
    return_all_scores: bool = True


class EmotionResponse(BaseModel):
    labels: List[str]
    top: str
    probs: Dict[str, float]
    confidence: float


def load_emotion_model():
    """Load the emotion classification model"""
    global _tokenizer, _model, _classifier
    
    if _classifier is not None:
        return  # Already loaded
    
    try:
        logger.info(f"Loading emotion model: {MODEL_NAME}")
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        _model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)
        _classifier = pipeline(
            "text-classification",
            model=_model,
            tokenizer=_tokenizer,
            return_all_scores=True,
            top_k=None
        )
        logger.info("Emotion model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load emotion model: {e}")
        raise


def classify_emotion(text: str) -> Dict:
    """
    Classify emotion in the given text
    
    Returns:
        {
            "top": str,
            "probs": Dict[str, float],
            "confidence": float,
            "labels": List[str]
        }
    """
    if _classifier is None:
        load_emotion_model()
    
    if not text or len(text.strip()) == 0:
        raise ValueError("Text cannot be empty")
    
    try:
        # Get predictions
        results = _classifier(text)[0]  # Returns list of {label, score}
        
        # Build probability dictionary
        probs = {item["label"]: item["score"] for item in results}
        
        # Get top emotion
        top_result = max(results, key=lambda x: x["score"])
        top_label = top_result["label"]
        confidence = top_result["score"]
        
        # Get all labels
        labels = [item["label"] for item in results]
        
        logger.info(f"Classified text (length: {len(text)}) - Top: {top_label} ({confidence:.3f})")
        
        return {
            "labels": labels,
            "top": top_label,
            "probs": probs,
            "confidence": confidence
        }
    
    except Exception as e:
        logger.error(f"Classification error: {e}")
        raise


def classify_batch(texts: List[str]) -> List[Dict]:
    """
    Classify emotions for multiple texts in batch
    """
    if _classifier is None:
        load_emotion_model()
    
    if not texts:
        raise ValueError("Texts list cannot be empty")
    
    try:
        results = []
        for text in texts:
            if text and len(text.strip()) > 0:
                predictions = _classifier(text)[0]
                probs = {item["label"]: item["score"] for item in predictions}
                top_result = max(predictions, key=lambda x: x["score"])
                
                results.append({
                    "text": text[:50] + "..." if len(text) > 50 else text,
                    "top": top_result["label"],
                    "confidence": top_result["score"],
                    "probs": probs
                })
            else:
                results.append({
                    "text": text,
                    "error": "Empty text"
                })
        
        return results
    
    except Exception as e:
        logger.error(f"Batch classification error: {e}")
        raise


# Standalone FastAPI app (optional, for microservice mode)
def create_emotion_app() -> FastAPI:
    """Create standalone FastAPI app for emotion service"""
    app = FastAPI(
        title="Emotion Classifier Service",
        description="Emotion classification using GoEmotions fine-tuned model",
        version="1.0.0"
    )
    
    @app.on_event("startup")
    async def startup_event():
        load_emotion_model()
    
    @app.get("/")
    async def root():
        return {
            "service": "emotion-classifier",
            "status": "running",
            "model": MODEL_NAME
        }
    
    @app.get("/health")
    async def health():
        return {
            "status": "healthy",
            "model_loaded": _classifier is not None
        }
    
    @app.post("/classify", response_model=EmotionResponse)
    async def classify_endpoint(request: EmotionRequest):
        if _classifier is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        try:
            result = classify_emotion(request.text)
            return EmotionResponse(**result)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Classification failed: {str(e)}")
    
    @app.post("/classify/batch")
    async def classify_batch_endpoint(texts: List[str]):
        if _classifier is None:
            raise HTTPException(status_code=503, detail="Model not loaded")
        
        try:
            results = classify_batch(texts)
            return {"results": results}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Batch classification failed: {str(e)}")
    
    return app


# For running as standalone service
if __name__ == "__main__":
    import uvicorn
    app = create_emotion_app()
    uvicorn.run(app, host="0.0.0.0", port=8001)

