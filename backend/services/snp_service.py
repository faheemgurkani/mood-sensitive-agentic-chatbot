"""
SNP-Universal-Embedding Service
Integrates with SNP model for 6-dimensional cognitive space analysis
Supports both Hugging Face Inference API and local model loading
"""
import httpx
import logging
import sys
import os
import json
from pathlib import Path
from typing import Dict, Optional, List
from pydantic import BaseModel
from config.settings import settings
import torch
import numpy as np
from transformers import AutoTokenizer

logger = logging.getLogger(__name__)

# SNP Model Configuration
# Default to Hugging Face Spaces API endpoint
# Can be overridden via environment variable
def get_snp_api_url():
    """Get SNP API URL from settings"""
    try:
        return settings.snp_api_url or 'https://router.huggingface.co/hf-inference/models/366dEgrees/SNP-Universal-Embedding'
    except AttributeError:
        return 'https://router.huggingface.co/hf-inference/models/366dEgrees/SNP-Universal-Embedding'

def get_snp_api_key():
    """Get SNP API key from settings (supports both SNP_API_KEY and HF_API_KEY)"""
    try:
        # Prefer snp_api_key if set, otherwise use hf_api_key
        return settings.snp_api_key or settings.hf_api_key
    except AttributeError:
        return None


class SNPCognitiveDimensions(BaseModel):
    """6-dimensional cognitive space representation"""
    affective_polarity: float  # Emotional valence (positive/negative)
    cognitive_dissonance: float  # Internal conflict/contradiction
    moral_alignment: float  # Ethical positioning
    temporal_reflection: float  # Time-awareness and memory
    causal_intention: float  # Purpose and goal-directedness
    self_projection: float  # Identity and self-awareness


class SNPResponse(BaseModel):
    """SNP model response"""
    reasoning_score: float  # Overall emotional coherence score
    cognitive_dimensions: SNPCognitiveDimensions
    interpretable_vector: List[float]  # Full 6D vector
    premise: str
    hypothesis: str


class SNPService:
    """Service for SNP-Universal-Embedding cognitive analysis"""
    
    def __init__(self, api_url: Optional[str] = None, api_key: Optional[str] = None):
        self.api_url = api_url or get_snp_api_url()
        self.api_key = api_key or get_snp_api_key()
        self.client = httpx.AsyncClient(timeout=30.0)
        if self.api_key:
            logger.info(f"SNP Service initialized with API: {self.api_url} (API key: {'*' * 10 + self.api_key[-4:] if len(self.api_key) > 4 else '***'})")
        else:
            logger.info(f"SNP Service initialized with API: {self.api_url} (no API key - using public endpoint)")
    
    async def analyze(
        self, 
        premise: str, 
        hypothesis: Optional[str] = None
    ) -> Dict:
        """
        Analyze text using SNP cognitive space model
        
        Args:
            premise: The main text/statement to analyze
            hypothesis: Optional hypothesis to compare against premise
                        If None, uses a neutral hypothesis for single-text analysis
        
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
                "hypothesis": str
            }
        """
        try:
            # If no hypothesis provided, use a neutral one for single-text analysis
            if hypothesis is None:
                hypothesis = "This statement reflects a balanced emotional state."
            
            # Prepare request payload
            # New Hugging Face router API format uses direct inputs, not nested
            payload = {
                "inputs": {
                    "premise": premise,
                    "hypothesis": hypothesis
                }
            }
            
            headers = {
                "Content-Type": "application/json"
            }
            
            # Add API key if available (required for new router endpoint)
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            else:
                logger.warning("SNP API key not provided - may fail with new router endpoint")
            
            # Call Hugging Face Inference API (new router endpoint)
            response = await self.client.post(
                self.api_url,
                json=payload,
                headers=headers
            )
            
            if response.status_code == 200:
                result = response.json()
                return self._parse_response(result, premise, hypothesis)
            elif response.status_code == 503:
                # Model is loading, wait and retry
                logger.warning("SNP model is loading, using fallback")
                return self._fallback_analysis(premise, hypothesis)
            elif response.status_code == 410:
                # Deprecated endpoint - log and use fallback
                logger.error(f"SNP API endpoint deprecated: {response.text}")
                return self._fallback_analysis(premise, hypothesis)
            else:
                logger.error(f"SNP API error: {response.status_code} - {response.text}")
                return self._fallback_analysis(premise, hypothesis)
        
        except httpx.TimeoutException:
            logger.error("SNP API timeout, using fallback")
            return self._fallback_analysis(premise, hypothesis)
        except Exception as e:
            logger.error(f"SNP analysis error: {e}")
            return self._fallback_analysis(premise, hypothesis)
    
    def _parse_response(self, api_response: Dict, premise: str, hypothesis: str) -> Dict:
        """
        Parse Hugging Face API response into structured format
        
        The actual response format may vary based on the model implementation.
        This is a flexible parser that handles common formats.
        """
        try:
            # Try to extract reasoning score and dimensions
            # Format may vary: could be direct dict or nested structure
            
            if isinstance(api_response, dict):
                # Check for direct dimension keys
                if "affective_polarity" in api_response:
                    dimensions = SNPCognitiveDimensions(**{
                        "affective_polarity": api_response.get("affective_polarity", 0.0),
                        "cognitive_dissonance": api_response.get("cognitive_dissonance", 0.0),
                        "moral_alignment": api_response.get("moral_alignment", 0.0),
                        "temporal_reflection": api_response.get("temporal_reflection", 0.0),
                        "causal_intention": api_response.get("causal_intention", 0.0),
                        "self_projection": api_response.get("self_projection", 0.0),
                    })
                # Check for nested structure
                elif "cognitive_dimensions" in api_response:
                    dims = api_response["cognitive_dimensions"]
                    dimensions = SNPCognitiveDimensions(**dims)
                # Check for array format (6 values)
                elif "vector" in api_response or "embedding" in api_response:
                    vector = api_response.get("vector") or api_response.get("embedding", [0.0] * 6)
                    if len(vector) >= 6:
                        dimensions = SNPCognitiveDimensions(
                            affective_polarity=vector[0],
                            cognitive_dissonance=vector[1],
                            moral_alignment=vector[2],
                            temporal_reflection=vector[3],
                            causal_intention=vector[4],
                            self_projection=vector[5]
                        )
                    else:
                        raise ValueError("Vector length insufficient")
                else:
                    # Try to extract from first element if it's a list
                    if isinstance(api_response, list) and len(api_response) > 0:
                        return self._parse_response(api_response[0], premise, hypothesis)
                    else:
                        raise ValueError("Unknown response format")
                
                # Extract reasoning score
                reasoning_score = api_response.get(
                    "reasoning_score",
                    api_response.get("score", 0.5)
                )
                
                # Extract or construct vector
                interpretable_vector = [
                    dimensions.affective_polarity,
                    dimensions.cognitive_dissonance,
                    dimensions.moral_alignment,
                    dimensions.temporal_reflection,
                    dimensions.causal_intention,
                    dimensions.self_projection
                ]
                
                return {
                    "reasoning_score": float(reasoning_score),
                    "cognitive_dimensions": dimensions.dict(),
                    "interpretable_vector": interpretable_vector,
                    "premise": premise,
                    "hypothesis": hypothesis
                }
            else:
                raise ValueError(f"Unexpected response type: {type(api_response)}")
        
        except Exception as e:
            logger.error(f"Error parsing SNP response: {e}, response: {api_response}")
            return self._fallback_analysis(premise, hypothesis)
    
    def _fallback_analysis(self, premise: str, hypothesis: str) -> Dict:
        """
        Fallback analysis when SNP API is unavailable
        Returns neutral values
        """
        logger.warning("Using fallback SNP analysis (neutral values)")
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
            "premise": premise,
            "hypothesis": hypothesis,
            "fallback": True
        }
    
    async def analyze_single_text(self, text: str) -> Dict:
        """
        Analyze a single text without hypothesis comparison
        Uses a neutral hypothesis for comparison
        """
        return await self.analyze(text, None)
    
    async def compare_texts(self, premise: str, hypothesis: str) -> Dict:
        """
        Compare two texts using SNP cognitive space
        Useful for conflict resolution and perspective alignment
        """
        return await self.analyze(premise, hypothesis)
    
    async def detect_emotional_dissonance(self, text: str) -> Dict:
        """
        Specifically detect emotional dissonance in text
        Returns cognitive_dissonance score and interpretation
        """
        result = await self.analyze_single_text(text)
        dissonance = result["cognitive_dimensions"]["cognitive_dissonance"]
        
        return {
            "dissonance_score": dissonance,
            "has_dissonance": abs(dissonance) > 0.3,  # Threshold for significant dissonance
            "interpretation": self._interpret_dissonance(dissonance),
            "full_analysis": result
        }
    
    def _interpret_dissonance(self, score: float) -> str:
        """Interpret cognitive dissonance score"""
        abs_score = abs(score)
        if abs_score < 0.2:
            return "Low dissonance - coherent emotional state"
        elif abs_score < 0.5:
            return "Moderate dissonance - some internal conflict"
        else:
            return "High dissonance - significant emotional contradiction"
    
    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()


class LocalSNPService:
    """Service for SNP-Universal-Embedding using local model"""
    
    def __init__(self, model_dir: Optional[str] = None):
        """
        Initialize local SNP model service
        
        Args:
            model_dir: Path to SNP model directory (default: backend/snp-universal-embedding)
        """
        self.model_dir = Path(model_dir) if model_dir else Path(__file__).parent.parent / 'snp-universal-embedding'
        self.model = None
        self.tokenizer = None
        self.embedding_dim = 6
        self._model_loaded = False
        self._load_model()
    
    def _load_model(self):
        """Load the local SNP model"""
        try:
            if not self.model_dir.exists():
                raise FileNotFoundError(f"SNP model directory not found: {self.model_dir}")
            
            # Add model directory to path
            sys.path.insert(0, str(self.model_dir))
            
            # Import CustomSNPModel
            from snp_universal_embedding import CustomSNPModel
            
            # Load config
            config_path = self.model_dir / 'config.json'
            with open(config_path, 'r') as f:
                custom_model_config_dict = json.load(f)
            
            # Get base model name
            base_model_name = custom_model_config_dict.get("base_model", "bert-base-uncased")
            
            # Instantiate model
            self.model = CustomSNPModel(base_model=base_model_name)
            
            # Load weights if available
            model_weights_path = self.model_dir / 'pytorch_model.bin'
            if model_weights_path.exists():
                try:
                    # Check if it's a Git LFS pointer
                    with open(model_weights_path, 'r') as f:
                        first_line = f.readline()
                        if not first_line.startswith('version https://git-lfs.github.com'):
                            # It's a real model file
                            state_dict = torch.load(model_weights_path, map_location=torch.device('cpu'))
                            clean_state_dict = {k.replace("module.", ""): v for k, v in state_dict.items()}
                            self.model.load_state_dict(clean_state_dict, strict=False)
                            logger.info("✓ SNP model weights loaded")
                except Exception as e:
                    logger.warning(f"⚠️  Could not load weights: {e} (using random initialization)")
            
            self.model.eval()
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(base_model_name)
            
            # Get embedding dimension
            self.embedding_dim = custom_model_config_dict.get("embedding_dimension", 6)
            
            self._model_loaded = True
            logger.info(f"✓ Local SNP model loaded successfully (dimension: {self.embedding_dim})")
            
        except Exception as e:
            logger.error(f"Failed to load local SNP model: {e}")
            self._model_loaded = False
            raise
    
    def _embedding_to_cognitive_dimensions(self, embedding: np.ndarray) -> Dict:
        """Convert 6D embedding to cognitive dimensions"""
        if len(embedding.shape) > 1:
            values = embedding[0]
        else:
            values = embedding
        
        if len(values) != 6:
            raise ValueError(f"Expected 6-dimensional embedding, got {len(values)}")
        
        return {
            "affective_polarity": float(values[0]),
            "cognitive_dissonance": float(values[1]),
            "moral_alignment": float(values[2]),
            "temporal_reflection": float(values[3]),
            "causal_intention": float(values[4]),
            "self_projection": float(values[5])
        }
    
    async def analyze(
        self, 
        premise: str, 
        hypothesis: Optional[str] = None
    ) -> Dict:
        """
        Analyze text using local SNP model
        
        Args:
            premise: The main text/statement to analyze
            hypothesis: Optional hypothesis to compare against premise
        
        Returns:
            {
                "reasoning_score": float,
                "cognitive_dimensions": {...},
                "interpretable_vector": List[float],
                "premise": str,
                "hypothesis": str,
                "fallback": False
            }
        """
        if not self._model_loaded:
            return self._fallback_analysis(premise, hypothesis or "")
        
        try:
            # If no hypothesis, use neutral one
            if hypothesis is None:
                hypothesis = "This statement reflects a balanced emotional state."
            
            # Tokenize premise
            premise_inputs = self.tokenizer(
                premise, 
                return_tensors="pt", 
                padding=True, 
                truncation=True
            )
            
            # Generate embedding for premise
            with torch.no_grad():
                premise_emb = self.model(**premise_inputs)
            
            # Convert to numpy
            premise_np = premise_emb.cpu().numpy()
            
            # Get cognitive dimensions
            dimensions_dict = self._embedding_to_cognitive_dimensions(premise_np)
            dimensions = SNPCognitiveDimensions(**dimensions_dict)
            
            # Extract vector
            if len(premise_np.shape) > 1:
                interpretable_vector = premise_np[0].tolist()
            else:
                interpretable_vector = premise_np.tolist()
            
            # Calculate reasoning score (mean of absolute values)
            reasoning_score = float(np.mean(np.abs(premise_np)))
            
            # If hypothesis provided, also encode it and calculate similarity
            if hypothesis and hypothesis != "This statement reflects a balanced emotional state.":
                hypothesis_inputs = self.tokenizer(
                    hypothesis,
                    return_tensors="pt",
                    padding=True,
                    truncation=True
                )
                with torch.no_grad():
                    hypothesis_emb = self.model(**hypothesis_inputs)
                
                hypothesis_np = hypothesis_emb.cpu().numpy()
                
                # Calculate cosine similarity
                premise_vec = premise_np[0] if len(premise_np.shape) > 1 else premise_np
                hypothesis_vec = hypothesis_np[0] if len(hypothesis_np.shape) > 1 else hypothesis_np
                
                similarity = np.dot(premise_vec, hypothesis_vec) / (
                    np.linalg.norm(premise_vec) * np.linalg.norm(hypothesis_vec)
                )
                
                # Adjust reasoning score based on similarity
                reasoning_score = float((reasoning_score + similarity) / 2)
            
            return {
                "reasoning_score": reasoning_score,
                "cognitive_dimensions": dimensions.dict(),
                "interpretable_vector": interpretable_vector,
                "premise": premise,
                "hypothesis": hypothesis,
                "fallback": False
            }
            
        except Exception as e:
            logger.error(f"Error in local SNP analysis: {e}")
            return self._fallback_analysis(premise, hypothesis or "")
    
    def _fallback_analysis(self, premise: str, hypothesis: str) -> Dict:
        """Fallback analysis when model fails"""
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
            "premise": premise,
            "hypothesis": hypothesis,
            "fallback": True
        }
    
    async def analyze_single_text(self, text: str) -> Dict:
        """Analyze a single text without hypothesis"""
        return await self.analyze(text, None)
    
    async def compare_texts(self, premise: str, hypothesis: str) -> Dict:
        """Compare two texts"""
        return await self.analyze(premise, hypothesis)
    
    async def close(self):
        """Cleanup (no-op for local model)"""
        pass


# Global instances
_snp_service: Optional[SNPService] = None
_local_snp_service: Optional[LocalSNPService] = None


def get_snp_service():
    """Get or create global SNP service instance (API or local based on settings)"""
    global _snp_service, _local_snp_service
    
    # Check if local model should be used
    use_local = getattr(settings, 'snp_use_local', False)
    
    if use_local:
        if _local_snp_service is None:
            try:
                _local_snp_service = LocalSNPService()
                logger.info("✓ Using local SNP model")
            except Exception as e:
                logger.error(f"Failed to load local SNP model, falling back to API: {e}")
                use_local = False
    
    if not use_local:
        if _snp_service is None:
            _snp_service = SNPService()
            logger.info("✓ Using SNP API service")
        return _snp_service
    else:
        return _local_snp_service


async def analyze_cognitive_space(text: str, hypothesis: Optional[str] = None) -> Dict:
    """
    Convenience function for cognitive space analysis
    """
    service = get_snp_service()
    return await service.analyze(text, hypothesis)

