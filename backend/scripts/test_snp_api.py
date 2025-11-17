"""
Test script for SNP-Universal-Embedding using local model
"""
import sys
import os
import asyncio
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

import torch
import torch.nn as nn
from transformers import AutoTokenizer, PretrainedConfig
import json
import logging
import numpy as np

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def load_local_snp_model():
    """Load SNP model from local repository"""
    model_dir = backend_dir / 'snp-universal-embedding'
    
    if not model_dir.exists():
        raise FileNotFoundError(f"SNP model directory not found: {model_dir}")
    
    # Add the cloned repository to sys.path
    sys.path.insert(0, str(model_dir))
    
    # Import CustomSNPModel
    from snp_universal_embedding import CustomSNPModel
    
    # Load config
    config_path = model_dir / 'config.json'
    with open(config_path, 'r') as f:
        custom_model_config_dict = json.load(f)
    
    # Get base model name
    base_model_name = custom_model_config_dict.get("base_model", "bert-base-uncased")
    
    # Instantiate CustomSNPModel
    custom_snp_model_instance = CustomSNPModel(base_model=base_model_name)
    
    # Load weights (if available)
    model_weights_path = model_dir / 'pytorch_model.bin'
    if model_weights_path.exists():
        try:
            # Check if it's a Git LFS pointer
            with open(model_weights_path, 'r') as f:
                first_line = f.readline()
                if first_line.startswith('version https://git-lfs.github.com'):
                    logger.warning("⚠️  Model file is a Git LFS pointer. Please run: git lfs pull")
                    logger.warning("   Using model without pretrained weights (will use random initialization)")
                else:
                    # It's a real model file
                    state_dict = torch.load(model_weights_path, map_location=torch.device('cpu'))
                    # Clean state dict (remove 'module.' prefix if present)
                    clean_state_dict = {k.replace("module.", ""): v for k, v in state_dict.items()}
                    custom_snp_model_instance.load_state_dict(clean_state_dict, strict=False)
                    logger.info("✓ Pretrained weights loaded")
        except Exception as e:
            logger.warning(f"⚠️  Could not load weights: {e}")
            logger.warning("   Using model without pretrained weights")
    else:
        logger.warning("⚠️  Model weights file not found. Using model without pretrained weights")
    
    custom_snp_model_instance.eval()
    
    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    
    # Get embedding dimension
    embedding_dim = custom_model_config_dict.get("embedding_dimension", 6)
    
    logger.info(f"✓ Model loaded: {base_model_name}")
    logger.info(f"✓ Embedding dimension: {embedding_dim}")
    
    return custom_snp_model_instance, tokenizer, embedding_dim


def test_local_model():
    """Test the local SNP model"""
    logger.info("=" * 70)
    logger.info("Testing Local SNP-Universal-Embedding Model")
    logger.info("=" * 70)
    logger.info("")
    
    try:
        # Load model
        logger.info("Loading model from local repository...")
        model, tokenizer, embedding_dim = load_local_snp_model()
        logger.info("✓ Model loaded successfully!")
        logger.info("")
        
        # Test cases
        test_cases = [
            {
                "name": "Single Text Analysis",
                "text": "I'm feeling really sad today and don't know what to do."
            },
            {
                "name": "Premise-Hypothesis Example",
                "text": "She knows he cheats but stays because she still loves him"
            },
            {
                "name": "Positive Emotion",
                "text": "I'm so happy and excited about my new job opportunity!"
            },
            {
                "name": "Moral Conflict",
                "text": "A student must decide between a scholarship and their family."
            }
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            logger.info(f"Test {i}/{len(test_cases)}: {test_case['name']}")
            logger.info("-" * 70)
            logger.info(f"Text: {test_case['text']}")
            logger.info("")
            
            # Tokenize
            inputs = tokenizer(test_case['text'], return_tensors="pt", padding=True, truncation=True)
            
            # Generate embedding
            with torch.no_grad():
                embedding = model(**inputs)
            
            # Convert to numpy
            if isinstance(embedding, torch.Tensor):
                embedding_np = embedding.cpu().numpy()
            else:
                embedding_np = embedding
            
            logger.info(f"✓ Embedding generated!")
            logger.info(f"  Shape: {embedding_np.shape}")
            logger.info(f"  Values: {embedding_np[0] if len(embedding_np.shape) > 1 else embedding_np}")
            logger.info("")
            
            # Map to cognitive dimensions (assuming order: affective_polarity, cognitive_dissonance, 
            # moral_alignment, temporal_reflection, causal_intention, self_projection)
            if len(embedding_np.shape) > 1:
                values = embedding_np[0]
            else:
                values = embedding_np
            
            if len(values) == 6:
                dimensions = {
                    "affective_polarity": float(values[0]),
                    "cognitive_dissonance": float(values[1]),
                    "moral_alignment": float(values[2]),
                    "temporal_reflection": float(values[3]),
                    "causal_intention": float(values[4]),
                    "self_projection": float(values[5])
                }
                
                logger.info("  Cognitive Dimensions:")
                for dim, value in dimensions.items():
                    logger.info(f"    {dim}: {value:.4f}")
                
                # Calculate reasoning score (mean of absolute values, normalized)
                reasoning_score = float(np.mean(np.abs(values)))
                logger.info(f"  Reasoning Score: {reasoning_score:.4f}")
                logger.info("")
        
        # Test premise-hypothesis comparison
        logger.info("=" * 70)
        logger.info("Testing Premise-Hypothesis Comparison")
        logger.info("=" * 70)
        logger.info("")
        
        premise = "She knows he cheats but stays because she still loves him"
        hypothesis = "Love can survive betrayal if it finds purpose in pain."
        
        logger.info(f"Premise: {premise}")
        logger.info(f"Hypothesis: {hypothesis}")
        logger.info("")
        
        # Encode both
        premise_inputs = tokenizer(premise, return_tensors="pt", padding=True, truncation=True)
        hypothesis_inputs = tokenizer(hypothesis, return_tensors="pt", padding=True, truncation=True)
        
        with torch.no_grad():
            premise_emb = model(**premise_inputs)
            hypothesis_emb = model(**hypothesis_inputs)
        
        premise_np = premise_emb.cpu().numpy()[0] if len(premise_emb.shape) > 1 else premise_emb.cpu().numpy()
        hypothesis_np = hypothesis_emb.cpu().numpy()[0] if len(hypothesis_emb.shape) > 1 else hypothesis_emb.cpu().numpy()
        
        # Calculate cosine similarity
        similarity = np.dot(premise_np, hypothesis_np) / (
            np.linalg.norm(premise_np) * np.linalg.norm(hypothesis_np)
        )
        
        logger.info(f"✓ Embeddings generated!")
        logger.info(f"  Premise embedding: {premise_np}")
        logger.info(f"  Hypothesis embedding: {hypothesis_np}")
        logger.info(f"  Cosine similarity: {similarity:.4f}")
        logger.info("")
        
        logger.info("=" * 70)
        logger.info("✓ All tests passed!")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"✗ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_local_model()
