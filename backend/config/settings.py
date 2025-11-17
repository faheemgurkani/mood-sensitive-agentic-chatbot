"""
Application settings and configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os
from pathlib import Path

# Find project root (parent of backend directory)
PROJECT_ROOT = Path(__file__).parent.parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # API Configuration
    app_name: str = "Mood-Sensitive Chatbot"
    backend_port: int = 8000
    frontend_url: str = "http://localhost:3000"
    
    # Groq LLM
    groq_api_key: Optional[str] = None
    
    # OpenAI (for embeddings and moderation)
    openai_api_key: Optional[str] = None
    
    # Database - PostgreSQL (Supabase or local)
    database_url: str = "postgresql://user:password@localhost:5432/chatbot_db"
    
    # Supabase (optional - for future Supabase client library usage)
    supabase_url: Optional[str] = None
    supabase_key: Optional[str] = None
    
    # Vector Store - Pinecone
    pinecone_api_key: Optional[str] = None
    pinecone_index_name: str = "chatbot-knowledge"  # Index name from Pinecone console
    vectorstore_type: str = "pinecone"  # pinecone, weaviate, milvus
    
    # Weaviate (if using)
    weaviate_url: Optional[str] = None
    
    # Milvus (if using)
    milvus_host: Optional[str] = None
    milvus_port: Optional[int] = None
    
    # LLM Configuration (Groq)
    llm_model: str = "llama-3.1-8b-instant"  # Updated from decommissioned llama-3.1-70b-versatile
    llm_temperature_default: float = 0.7
    llm_temperature_sensitive: float = 0.2
    llm_max_tokens: int = 512
    llm_streaming: bool = True
    
    # Embeddings
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    
    # Safety & Moderation
    enable_moderation: bool = True
    moderation_threshold: float = 0.8
    
    # RAG Configuration
    rag_top_k: int = 4
    rag_score_threshold: float = 0.7
    
    # Conversation settings
    max_conversation_history: int = 10
    emotion_history_length: int = 5
    
    # SNP-Universal-Embedding Configuration
    # Model ID: 366dEgrees/SNP-Universal-Embedding (SentenceTransformer model)
    # Updated to use new Hugging Face router endpoint (api-inference.huggingface.co is deprecated)
    snp_api_url: Optional[str] = "https://router.huggingface.co/hf-inference/models/366dEgrees/SNP-Universal-Embedding"
    snp_model_id: str = "366dEgrees/SNP-Universal-Embedding"  # SentenceTransformer model ID
    snp_use_local: bool = True  # If True, load model locally from backend/snp-universal-embedding (recommended)
    snp_model_dir: Optional[str] = None  # Optional: custom path to SNP model directory
    snp_api_key: Optional[str] = None  # Optional: for private models or rate limits (also accepts HF_API_KEY)
    hf_api_key: Optional[str] = None  # Hugging Face API key (alias for snp_api_key)
    enable_snp_analysis: bool = True  # Enable/disable SNP cognitive analysis
    
    # Logging
    log_level: str = "INFO"
    
    class Config:
        # Look for .env in project root (parent of backend directory)
        env_file = str(ENV_FILE) if ENV_FILE.exists() else ".env"
        case_sensitive = False
        extra = "ignore"  # Ignore extra env vars that aren't in the model


# Global settings instance
settings = Settings()

