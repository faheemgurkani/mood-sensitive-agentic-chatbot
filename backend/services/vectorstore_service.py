"""
Vector Store Service - Uses official Pinecone Python SDK
"""
import logging
import os
from typing import List, Dict, Optional
from abc import ABC, abstractmethod
from langchain_openai import OpenAIEmbeddings
from config.settings import settings

logger = logging.getLogger(__name__)


class VectorStoreBase(ABC):
    """Abstract base class for vector stores"""
    
    @abstractmethod
    async def add_documents(self, documents: List[Dict]) -> List[str]:
        """Add documents to the vector store"""
        pass
    
    @abstractmethod
    async def search(self, query: str, top_k: int = 4) -> List[Dict]:
        """Search for similar documents"""
        pass
    
    @abstractmethod
    async def delete(self, ids: List[str]) -> bool:
        """Delete documents by IDs"""
        pass


class PineconeVectorStore(VectorStoreBase):
    """
    Pinecone implementation using official Pinecone Python SDK
    
    Uses:
    - Official Pinecone SDK (not LangChain wrapper)
    - OpenAI embeddings for generating vectors
    - Session-isolated metadata filtering
    """
    
    def __init__(self):
        try:
            from pinecone import Pinecone
            
            if not settings.pinecone_api_key:
                raise ValueError("PINECONE_API_KEY not set in environment")
            
            # Initialize Pinecone client with official SDK
            self.pc = Pinecone(api_key=settings.pinecone_api_key)
            self.index_name = settings.pinecone_index_name or "chatbot-knowledge"
            
            # Check if index exists
            existing_indexes = self.pc.list_indexes().names()
            
            if self.index_name not in existing_indexes:
                logger.warning(f"Index '{self.index_name}' not found. Please create it in Pinecone console.")
                logger.info(f"Create index with: name='{self.index_name}', dimension={settings.embedding_dimensions}, metric='cosine'")
                raise ValueError(f"Pinecone index '{self.index_name}' does not exist. Create it first in Pinecone console.")
            
            # Connect to existing index
            self.index = self.pc.Index(self.index_name)
            
            # Initialize OpenAI embeddings for generating vectors
            self.embeddings = OpenAIEmbeddings(
                model=settings.embedding_model,
                openai_api_key=settings.openai_api_key
            )
            
            logger.info(f"Pinecone vector store initialized: index='{self.index_name}', dimension={settings.embedding_dimensions}")
        
        except Exception as e:
            logger.error(f"Failed to initialize Pinecone: {e}")
            raise
    
    async def add_documents(self, documents: List[Dict]) -> List[str]:
        """Add documents with embeddings to Pinecone"""
        try:
            vectors = []
            ids = []
            
            for doc in documents:
                doc_id = doc.get("id")
                text = doc.get("text", "")
                metadata = doc.get("metadata", {})
                
                # Generate embedding
                embedding = await self.embeddings.aembed_query(text)
                
                # Ensure session_id is in metadata for filtering
                vector_metadata = {
                    **metadata,
                    "text": text,
                    "session_id": metadata.get("session_id", "unknown")
                }
                
                vectors.append({
                    "id": doc_id,
                    "values": embedding,
                    "metadata": vector_metadata
                })
                ids.append(doc_id)
            
            # Upsert to Pinecone using official SDK
            # Pinecone SDK upsert expects list of vectors
            self.index.upsert(vectors=vectors)
            logger.info(f"Added {len(vectors)} documents to Pinecone index '{self.index_name}' with session metadata")
            
            return ids
        
        except Exception as e:
            logger.error(f"Error adding documents to Pinecone: {e}")
            raise
    
    async def search(self, query: str, top_k: int = 4, session_id: str = None) -> List[Dict]:
        """Search Pinecone for similar documents with session filtering"""
        try:
            # Generate query embedding
            query_embedding = await self.embeddings.aembed_query(query)
            
            # Build filter for session isolation
            filter_dict = None
            if session_id:
                filter_dict = {"session_id": {"$eq": session_id}}
            
            # Search with optional filter using official Pinecone SDK
            query_params = {
                "vector": query_embedding,
                "top_k": top_k,
                "include_metadata": True
            }
            
            # Add filter if session_id provided (for privacy isolation)
            if filter_dict:
                query_params["filter"] = filter_dict
            
            results = self.index.query(**query_params)
            
            # Format results
            documents = []
            for match in results.matches:
                documents.append({
                    "id": match.id,
                    "score": match.score,
                    "text": match.metadata.get("text", ""),
                    "metadata": match.metadata
                })
            
            logger.info(f"Found {len(documents)} similar documents for session {session_id}")
            return documents
        
        except Exception as e:
            logger.error(f"Error searching Pinecone: {e}")
            return []
    
    async def delete(self, ids: List[str]) -> bool:
        """Delete vectors from Pinecone"""
        try:
            self.index.delete(ids=ids)
            logger.info(f"Deleted {len(ids)} documents from Pinecone")
            return True
        except Exception as e:
            logger.error(f"Error deleting from Pinecone: {e}")
            return False


class WeaviateVectorStore(VectorStoreBase):
    """Weaviate implementation (placeholder for extensibility)"""
    
    def __init__(self):
        # TODO: Implement Weaviate client
        logger.info("Weaviate vector store - not yet implemented")
        raise NotImplementedError("Weaviate support coming soon")
    
    async def add_documents(self, documents: List[Dict]) -> List[str]:
        raise NotImplementedError()
    
    async def search(self, query: str, top_k: int = 4) -> List[Dict]:
        raise NotImplementedError()
    
    async def delete(self, ids: List[str]) -> bool:
        raise NotImplementedError()


class VectorStoreService:
    """Factory for vector store implementations"""
    
    def __init__(self):
        self.store = self._initialize_store()
    
    def _initialize_store(self) -> VectorStoreBase:
        """Initialize the configured vector store"""
        store_type = settings.vectorstore_type.lower()
        
        if store_type == "pinecone":
            return PineconeVectorStore()
        elif store_type == "weaviate":
            return WeaviateVectorStore()
        else:
            logger.error(f"Unknown vector store type: {store_type}")
            raise ValueError(f"Unsupported vector store: {store_type}")
    
    async def add_documents(self, documents: List[Dict]) -> List[str]:
        """Add documents to vector store"""
        return await self.store.add_documents(documents)
    
    async def search(self, query: str, top_k: int = None, session_id: str = None) -> List[Dict]:
        """Search for similar documents with optional session filtering"""
        if top_k is None:
            top_k = settings.rag_top_k
        return await self.store.search(query, top_k, session_id)
    
    async def delete(self, ids: List[str]) -> bool:
        """Delete documents"""
        return await self.store.delete(ids)


# Global instance
vectorstore_service = VectorStoreService()

