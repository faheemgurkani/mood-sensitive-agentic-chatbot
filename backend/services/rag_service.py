"""
RAG Service - Retrieval Augmented Generation
"""
import logging
from typing import List, Dict, Tuple
from services.vectorstore_service import vectorstore_service
from config.settings import settings

logger = logging.getLogger(__name__)


class RAGService:
    """Manages retrieval of relevant context for conversations"""
    
    def __init__(self):
        self.vectorstore = vectorstore_service
        self.top_k = settings.rag_top_k
        self.score_threshold = settings.rag_score_threshold
        logger.info(f"RAG service initialized (top_k={self.top_k})")
    
    async def retrieve_context(
        self,
        query: str,
        conversation_history: List[Dict] = None,
        session_id: str = None
    ) -> tuple[str, List[Dict]]:
        """
        Retrieve relevant context for the current query (session-isolated)
        
        Args:
            query: User's current message
            conversation_history: Recent conversation messages
            session_id: Session identifier for filtering
        
        Returns:
            (formatted_evidence_string, list_of_citation_objects)
            Citation format: [{"id": int, "text": str, "doc_id": str, "session_id": str, "score": float}]
        """
        try:
            # Build enhanced query from current message + recent context
            enhanced_query = self._build_enhanced_query(query, conversation_history)
            
            # Search vector store WITH session filtering for privacy
            results = await self.vectorstore.search(
                query=enhanced_query,
                top_k=self.top_k,
                session_id=session_id  # Filter by session for privacy!
            )
            
            # Filter by score threshold
            relevant_docs = [
                doc for doc in results
                if doc.get("score", 0) >= self.score_threshold
            ]
            
            if not relevant_docs:
                logger.info(f"No relevant context found above threshold for session {session_id}")
                return "", []
            
            # Build citations
            citations = []
            for i, doc in enumerate(relevant_docs, 1):
                doc_id = doc.get("id", f"doc_{i}")
                text = doc.get("text", "")
                score = doc.get("score", 0)
                metadata = doc.get("metadata", {})
                
                # Truncate text for citation
                citation_text = text[:150] + "..." if len(text) > 150 else text
                
                citations.append({
                    "id": i,
                    "text": citation_text,
                    "doc_id": doc_id,
                    "session_id": session_id or "unknown",
                    "score": score,
                    "visibility": "private"  # All session data is private
                })
            
            # Format evidence for LLM prompt
            evidence = self._format_evidence(relevant_docs)
            
            logger.info(f"Retrieved {len(relevant_docs)} relevant documents for session {session_id}")
            return evidence, citations
        
        except Exception as e:
            logger.error(f"RAG retrieval error: {e}")
            return "", []
    
    def _build_enhanced_query(
        self,
        current_query: str,
        conversation_history: List[Dict] = None
    ) -> str:
        """Enhance query with recent conversation context"""
        if not conversation_history:
            return current_query
        
        # Take last 2-3 exchanges for context
        recent = conversation_history[-4:] if len(conversation_history) > 4 else conversation_history
        
        context_parts = []
        for msg in recent:
            if msg.get("sender") == "user":
                context_parts.append(msg.get("text", ""))
        
        # Combine with current query (weighted toward current)
        if context_parts:
            enhanced = f"{current_query} {' '.join(context_parts[-2:])}"
            return enhanced
        
        return current_query
    
    def _format_evidence(self, documents: List[Dict]) -> str:
        """Format retrieved documents into evidence string"""
        if not documents:
            return ""
        
        evidence_parts = []
        for i, doc in enumerate(documents, 1):
            text = doc.get("text", "")
            score = doc.get("score", 0)
            
            # Truncate very long documents
            if len(text) > 200:
                text = text[:200] + "..."
            
            evidence_parts.append(f"[{i}] (relevance: {score:.2f}) {text}")
        
        return "\n".join(evidence_parts)
    
    async def add_conversation_to_index(
        self,
        message_id: str,
        text: str,
        metadata: Dict
    ) -> bool:
        """
        Add a conversation message to the vector index
        
        Args:
            message_id: Unique message identifier
            text: Message text
            metadata: Additional metadata (emotion, timestamp, session_id, etc.)
        
        Returns:
            Success boolean
        """
        try:
            # Ensure session_id is in metadata for proper filtering
            if "session_id" not in metadata:
                logger.warning(f"session_id missing in metadata for message {message_id}")
                return False
            
            document = {
                "id": message_id,
                "text": text,
                "metadata": metadata
            }
            
            await self.vectorstore.add_documents([document])
            logger.info(f"Added message {message_id} to vector index for session {metadata.get('session_id')}")
            return True
        
        except Exception as e:
            logger.error(f"Error adding to vector index: {e}")
            return False


# Global instance
rag_service = RAGService()

