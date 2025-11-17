"""
Session Service - Manages chat session limits and tracking
"""
import logging
from typing import List, Dict, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from models.database import SessionMetadata, Conversation, EmotionHistory, AuditLog, get_db

logger = logging.getLogger(__name__)

MAX_SESSIONS_PER_USER = 3


class SessionService:
    """Manages session limits and lifecycle"""
    
    @staticmethod
    def get_user_sessions(user_identifier: str, db: Session) -> List[SessionMetadata]:
        """Get all active sessions for a user"""
        try:
            sessions = db.query(SessionMetadata).filter(
                SessionMetadata.user_identifier == user_identifier,
                SessionMetadata.is_active == True
            ).order_by(SessionMetadata.last_activity.desc()).all()
            
            return sessions
        except Exception as e:
            logger.error(f"Error fetching user sessions: {e}")
            return []
    
    @staticmethod
    def can_create_session(user_identifier: str, db: Session) -> tuple[bool, Optional[str]]:
        """
        Check if user can create a new session
        
        Returns:
            (can_create, error_message)
        """
        try:
            active_sessions = SessionService.get_user_sessions(user_identifier, db)
            
            if len(active_sessions) >= MAX_SESSIONS_PER_USER:
                return False, f"Session limit reached ({MAX_SESSIONS_PER_USER} active chats). Please delete an old chat to continue."
            
            return True, None
        
        except Exception as e:
            logger.error(f"Error checking session limit: {e}")
            return True, None  # Allow on error to not block users
    
    @staticmethod
    def create_or_update_session(
        session_id: str,
        user_identifier: str,
        db: Session
    ) -> Optional[SessionMetadata]:
        """Create new session or update existing"""
        try:
            # Always use current time for fresh timestamps
            now = datetime.utcnow()
            
            # Check if session exists and belongs to user
            session = db.query(SessionMetadata).filter(
                SessionMetadata.session_id == session_id,
                SessionMetadata.user_identifier == user_identifier
            ).first()
            
            if session:
                # Session exists - update last_activity with FRESH timestamp
                session.last_activity = now
                logger.debug(f"Updated last_activity for existing session {session_id} to {now.isoformat()}")
            else:
                # Session doesn't exist - create new one with FRESH timestamps
                # Check limit before creating
                can_create, error = SessionService.can_create_session(user_identifier, db)
                if not can_create:
                    logger.warning(f"Cannot create session for user {user_identifier}: {error}")
                    return None
                
                # Create new session with FRESH timestamps (always use current time)
                # IMPORTANT: Explicitly set both timestamps to ensure they're fresh
                session = SessionMetadata(
                    session_id=session_id,
                    user_identifier=user_identifier,
                    created_at=now,  # Explicitly set to current time
                    last_activity=now,  # Explicitly set to current time
                    message_count=0,  # Start at 0, will be incremented when messages are saved
                    is_active=True
                )
                db.add(session)
                logger.info(f"Created NEW session {session_id} for user {user_identifier} at {now.isoformat()}")
            
            db.commit()
            # Refresh the session to ensure we have the latest data
            db.refresh(session)
            logger.debug(f"Session {session_id} - created_at: {session.created_at.isoformat()}, last_activity: {session.last_activity.isoformat()}")
            return session
        
        except Exception as e:
            logger.error(f"Error creating/updating session: {e}", exc_info=True)
            db.rollback()
            return None
    
    @staticmethod
    async def delete_session(session_id: str, user_identifier: str, db: Session) -> bool:
        """
        Delete a session and all its data (HARD DELETE for prototype/testing)
        Completely removes all records associated with the session
        
        Returns:
            Success boolean
        """
        try:
            logger.info(f"Deleting session {session_id} for user {user_identifier}")
            
            # Verify session belongs to user
            session = db.query(SessionMetadata).filter(
                SessionMetadata.session_id == session_id,
                SessionMetadata.user_identifier == user_identifier
            ).first()
            
            if not session:
                logger.warning(f"Session {session_id} not found or doesn't belong to user {user_identifier}")
                return False
            
            # Get message IDs before deleting conversations (needed for redaction logs and Pinecone)
            message_ids = db.query(Conversation.id).filter(
                Conversation.session_id == session_id
            ).all()
            message_id_list = [msg_id[0] for msg_id in message_ids]
            logger.info(f"Found {len(message_id_list)} messages in session {session_id}")
            
            # Delete redaction logs for messages in this session
            redaction_logs_deleted = 0
            if message_id_list:
                from models.database import RedactionLog
                redaction_logs_deleted = db.query(RedactionLog).filter(
                    RedactionLog.message_id.in_(message_id_list)
                ).delete(synchronize_session=False)
            
            # Delete conversations (HARD DELETE)
            conversations_deleted = db.query(Conversation).filter(
                Conversation.session_id == session_id
            ).delete(synchronize_session=False)
            
            # Delete emotion history (HARD DELETE)
            emotion_history_deleted = db.query(EmotionHistory).filter(
                EmotionHistory.session_id == session_id
            ).delete(synchronize_session=False)
            
            # Delete audit logs for this session (HARD DELETE)
            audit_logs_deleted = db.query(AuditLog).filter(
                AuditLog.session_id == session_id
            ).delete(synchronize_session=False)
            
            # Hard delete the session record itself
            db.delete(session)
            
            # Commit all database deletions
            db.commit()
            logger.info(f"Database deletions committed for session {session_id}")
            
            # Delete vectors from Pinecone (if any message IDs exist)
            pinecone_deleted = 0
            if message_id_list:
                try:
                    from services.vectorstore_service import vectorstore_service
                    # Delete vectors by message IDs (vectors are stored with message IDs as their IDs)
                    if await vectorstore_service.delete(message_id_list):
                        pinecone_deleted = len(message_id_list)
                        logger.info(f"Deleted {pinecone_deleted} vectors from Pinecone for session {session_id}")
                except Exception as e:
                    logger.warning(f"Could not delete Pinecone vectors for session {session_id}: {e}")
            
            # Delete memory files for this session
            memory_deleted = False
            try:
                from services.memory_service import memory_service
                memory_service.clear_memory(session_id)
                memory_deleted = True
                logger.info(f"Deleted memory files for session {session_id}")
            except Exception as e:
                logger.warning(f"Could not delete memory files for session {session_id}: {e}")
            
            # Verify deletion - check if any data remains for this session
            remaining_conversations = db.query(Conversation).filter(
                Conversation.session_id == session_id
            ).count()
            remaining_emotions = db.query(EmotionHistory).filter(
                EmotionHistory.session_id == session_id
            ).count()
            remaining_audit = db.query(AuditLog).filter(
                AuditLog.session_id == session_id
            ).count()
            remaining_session = db.query(SessionMetadata).filter(
                SessionMetadata.session_id == session_id
            ).count()
            
            if remaining_conversations > 0 or remaining_emotions > 0 or remaining_audit > 0 or remaining_session > 0:
                logger.error(f"Deletion incomplete for session {session_id}! Remaining: {remaining_session} session, {remaining_conversations} conversations, {remaining_emotions} emotions, {remaining_audit} audit logs")
                return False
            
            logger.info(f"✓ Hard deleted session {session_id} for user {user_identifier} (conversations: {conversations_deleted}, emotions: {emotion_history_deleted}, audit: {audit_logs_deleted}, redactions: {redaction_logs_deleted}, pinecone: {pinecone_deleted}, memory: {memory_deleted})")
            return True
        
        except Exception as e:
            logger.error(f"Error deleting session {session_id}: {e}", exc_info=True)
            db.rollback()
            return False
    
    @staticmethod
    def get_session_info(session_id: str, db: Session) -> Optional[Dict]:
        """Get detailed session information"""
        try:
            session = db.query(SessionMetadata).filter(
                SessionMetadata.session_id == session_id,
                SessionMetadata.is_active == True
            ).first()
            
            if not session:
                return None
            
            # Get message count
            message_count = db.query(Conversation).filter(
                Conversation.session_id == session_id
            ).count()
            
            return {
                "session_id": session.session_id,
                "created_at": session.created_at.isoformat(),
                "last_activity": session.last_activity.isoformat(),
                "message_count": message_count,
                "is_active": session.is_active
            }
        
        except Exception as e:
            logger.error(f"Error getting session info: {e}")
            return None
    
    @staticmethod
    async def clear_all_sessions(db: Session) -> bool:
        """
        Clear all sessions and related data (for prototype/testing)
        HARD DELETE - removes all records completely
        
        Returns:
            Success boolean
        """
        try:
            logger.info("Starting complete cleanup of all chat data...")
            
            # Get all message IDs before deleting (needed for Pinecone and redaction logs)
            message_ids = db.query(Conversation.id).all()
            message_id_list = [msg_id[0] for msg_id in message_ids]
            logger.info(f"Found {len(message_id_list)} messages to clean up")
            
            # Get all session IDs before deleting (for verification and memory cleanup)
            session_ids = db.query(SessionMetadata.session_id).all()
            session_id_list = [sid[0] for sid in session_ids]
            logger.info(f"Found {len(session_id_list)} sessions to clean up: {session_id_list}")
            
            # Delete redaction logs
            redaction_logs_deleted = 0
            if message_id_list:
                from models.database import RedactionLog
                redaction_logs_deleted = db.query(RedactionLog).filter(
                    RedactionLog.message_id.in_(message_id_list)
                ).delete(synchronize_session=False)
            
            # Delete all conversations (HARD DELETE)
            conversations_deleted = db.query(Conversation).delete(synchronize_session=False)
            
            # Delete all emotion history (HARD DELETE)
            emotion_history_deleted = db.query(EmotionHistory).delete(synchronize_session=False)
            
            # Delete all audit logs (HARD DELETE)
            audit_logs_deleted = db.query(AuditLog).delete(synchronize_session=False)
            
            # Delete all session metadata (HARD DELETE)
            sessions_deleted = db.query(SessionMetadata).delete(synchronize_session=False)
            
            # Commit all database deletions
            db.commit()
            logger.info(f"Database cleanup committed: {sessions_deleted} sessions, {conversations_deleted} conversations, {emotion_history_deleted} emotion records, {audit_logs_deleted} audit logs, {redaction_logs_deleted} redaction logs")
            
            # Delete all vectors from Pinecone
            pinecone_deleted = 0
            if message_id_list:
                try:
                    from services.vectorstore_service import vectorstore_service
                    if await vectorstore_service.delete(message_id_list):
                        pinecone_deleted = len(message_id_list)
                        logger.info(f"Deleted {pinecone_deleted} vectors from Pinecone")
                except Exception as e:
                    logger.warning(f"Could not delete Pinecone vectors: {e}")
            
            # Delete all memory files from .state/memory directory
            memory_deleted = 0
            try:
                from pathlib import Path
                import shutil
                memory_dir = Path(".state/memory")
                if memory_dir.exists():
                    # Delete all session directories in memory
                    for session_dir in memory_dir.iterdir():
                        if session_dir.is_dir():
                            shutil.rmtree(session_dir)
                            memory_deleted += 1
                    logger.info(f"Deleted {memory_deleted} memory directories from .state/memory")
            except Exception as e:
                logger.warning(f"Could not delete memory files: {e}")
            
            # Delete all log files from logs directory
            logs_deleted = 0
            try:
                from pathlib import Path
                import os
                logs_dir = Path("logs")
                if logs_dir.exists():
                    # Delete all JSONL log files
                    for log_file in logs_dir.glob("*.jsonl"):
                        try:
                            os.remove(log_file)
                            logs_deleted += 1
                            logger.info(f"Deleted log file: {log_file}")
                        except Exception as e:
                            logger.warning(f"Could not delete log file {log_file}: {e}")
            except Exception as e:
                logger.warning(f"Could not delete log files: {e}")
            
            # Delete entire .state directory if it exists (comprehensive cleanup)
            try:
                from pathlib import Path
                import shutil
                state_dir = Path(".state")
                if state_dir.exists():
                    shutil.rmtree(state_dir)
                    logger.info(f"Deleted entire .state directory for complete cleanup")
            except Exception as e:
                logger.warning(f"Could not delete .state directory: {e}")
            
            # Verify cleanup - check if any sessions remain
            remaining_sessions = db.query(SessionMetadata).count()
            remaining_conversations = db.query(Conversation).count()
            
            if remaining_sessions > 0 or remaining_conversations > 0:
                logger.error(f"Cleanup incomplete! Remaining: {remaining_sessions} sessions, {remaining_conversations} conversations")
                return False
            
            logger.info(f"✓ Complete cleanup successful: {sessions_deleted} sessions, {conversations_deleted} conversations, {emotion_history_deleted} emotion records, {audit_logs_deleted} audit logs, {redaction_logs_deleted} redaction logs, {pinecone_deleted} pinecone vectors, {memory_deleted} memory directories, {logs_deleted} log files")
            return True
        
        except Exception as e:
            logger.error(f"Error clearing all sessions: {e}", exc_info=True)
            db.rollback()
            return False


# Global instance
session_service = SessionService()

