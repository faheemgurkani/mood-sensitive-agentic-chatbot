"""
FastAPI Gateway - Main application with WebSocket streaming
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import Dict, List
import logging
import json
import uuid
from datetime import datetime
from uvicorn.protocols.utils import ClientDisconnected

from config.settings import settings
from models.database import init_db, get_db, Conversation, EmotionHistory, SessionMetadata
from models.schemas import (
    SendMessageRequest, SendMessageResponse,
    SessionHistoryResponse, ChatMessage, MessageMetadata,
    EmotionData, ModerationData
)
from workflows.langgraph_workflow import workflow
from services.session_service import session_service
from services.memory_service import memory_service
from services.emotion_service import load_emotion_model
from services.emotion_client import emotion_client
from services.llm_service import llm_service
from services.moderation_service import ModerationService
from models.database import EmotionHistory

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import vectorstore_service with error handling (after logger is configured)
try:
    from services.vectorstore_service import vectorstore_service
except Exception as e:
    logger.warning(f"Vector store service import failed: {e}")
    vectorstore_service = None

# Initialize FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="Mood-sensitive chatbot with emotion detection and safety protocols",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket connection manager
class ConnectionManager:
    """Manages active WebSocket connections"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
    
    async def connect(self, session_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"WebSocket connected: {session_id}")
    
    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            logger.info(f"WebSocket disconnected: {session_id}")
    
    async def send_message(self, session_id: str, message: dict):
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].send_json(message)
            except Exception as e:
                logger.error(f"Error sending message to {session_id}: {e}")


manager = ConnectionManager()

# Global flag to track if startup cleanup is complete
_startup_cleanup_complete = False


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup - preload models and verify API connections"""
    logger.info("=" * 60)
    logger.info("Starting application - Initializing services...")
    logger.info("=" * 60)
    
    startup_errors = []
    
    # 1. Initialize database
    logger.info("[1/6] Initializing database...")
    try:
        db_result = init_db()
        if db_result is None:
            logger.warning("Database connection unavailable - continuing in limited mode")
        else:
            logger.info("✓ Database initialized successfully")
            
            # Clear all chat data on startup (for prototype/testing)
            logger.info("=" * 60)
            logger.info("CLEANUP: Clearing all chat data on startup (prototype mode)")
            logger.info("=" * 60)
            try:
                from models.database import SessionLocal
                if SessionLocal is not None:
                    db = SessionLocal()
                    try:
                        success = await session_service.clear_all_sessions(db)
                        if success:
                            global _startup_cleanup_complete
                            _startup_cleanup_complete = True
                            logger.info("=" * 60)
                            logger.info("✓ CLEANUP SUCCESS: All chat data cleared (prototype mode)")
                            logger.info("=" * 60)
                        else:
                            logger.error("=" * 60)
                            logger.error("✗ CLEANUP FAILED: Some data may remain")
                            logger.error("=" * 60)
                    except Exception as e:
                        logger.error(f"✗ CLEANUP ERROR: Could not clear chat data: {e}", exc_info=True)
                    finally:
                        db.close()
                else:
                    logger.warning("Database not initialized - skipping cleanup")
            except Exception as e:
                logger.error(f"✗ CLEANUP SKIPPED: {e}", exc_info=True)
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {e}")
        startup_errors.append(f"Database: {str(e)}")
    
    # 2. Preload Hugging Face emotion model
    logger.info("[2/6] Preloading emotion classification model (Hugging Face)...")
    try:
        load_emotion_model()
        # Test the model with a simple classification (async)
        test_result = await emotion_client.classify("Hello, I'm happy!")
        logger.info(f"✓ Emotion model loaded and tested successfully (test: {test_result['top']})")
    except Exception as e:
        logger.error(f"✗ Emotion model loading failed: {e}")
        startup_errors.append(f"Emotion Model: {str(e)}")
        logger.warning("Emotion classification will use fallback (neutral)")
    
    # 3. Verify Groq API key and test connection
    logger.info("[3/6] Verifying Groq API connection...")
    try:
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY not set in environment")
        
        # Test Groq connection with a simple request
        test_response = await llm_service.client.chat.completions.create(
            model=llm_service.model,
            messages=[{"role": "user", "content": "test"}],
            max_tokens=5
        )
        logger.info(f"✓ Groq API verified successfully (model: {llm_service.model})")
    except Exception as e:
        logger.error(f"✗ Groq API verification failed: {e}")
        startup_errors.append(f"Groq API: {str(e)}")
    
    # 4. Verify OpenAI API key and test connection
    logger.info("[4/6] Verifying OpenAI API connection...")
    try:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY not set in environment")
        
        from openai import AsyncOpenAI
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        
        # Test OpenAI with a simple moderation check
        moderation_service = ModerationService()
        test_mod = await moderation_service._openai_moderation("test")
        logger.info(f"✓ OpenAI API verified successfully (moderation: {test_mod.get('flagged', False)})")
    except Exception as e:
        logger.error(f"✗ OpenAI API verification failed: {e}")
        startup_errors.append(f"OpenAI API: {str(e)}")
    
    # 5. Verify Pinecone API key and test connection
    logger.info("[5/6] Verifying Pinecone API connection...")
    try:
        if not settings.pinecone_api_key:
            raise ValueError("PINECONE_API_KEY not set in environment")
        
        # Test Pinecone connection
        from pinecone import Pinecone
        pc = Pinecone(api_key=settings.pinecone_api_key)
        indexes = pc.list_indexes().names()
        
        if settings.pinecone_index_name not in indexes:
            raise ValueError(f"Pinecone index '{settings.pinecone_index_name}' not found. Available: {indexes}")
        
        # Test index connection
        index = pc.Index(settings.pinecone_index_name)
        stats = index.describe_index_stats()
        logger.info(f"✓ Pinecone API verified successfully (index: {settings.pinecone_index_name}, vectors: {stats.get('total_vector_count', 0)})")
    except Exception as e:
        logger.error(f"✗ Pinecone API verification failed: {e}")
        startup_errors.append(f"Pinecone API: {str(e)}")
        logger.warning("RAG functionality will be limited without Pinecone")
    
    # 6. Initialize vector store service
    logger.info("[6/6] Initializing vector store service...")
    try:
        if vectorstore_service is None:
            raise ValueError("Vector store service not imported")
        
        # Vector store service is initialized when imported
        # Check if the underlying store has an index
        if hasattr(vectorstore_service, 'store') and hasattr(vectorstore_service.store, 'index'):
            logger.info("✓ Vector store service ready")
        else:
            logger.warning("Vector store service not fully initialized (may be optional)")
    except Exception as e:
        logger.error(f"✗ Vector store initialization failed: {e}")
        startup_errors.append(f"Vector Store: {str(e)}")
    
    # Summary
    logger.info("=" * 60)
    if startup_errors:
        logger.warning(f"Application started with {len(startup_errors)} warning(s):")
        for error in startup_errors:
            logger.warning(f"  - {error}")
        logger.warning("Some features may be unavailable")
    else:
        logger.info("✓ All services initialized successfully!")
    logger.info("=" * 60)
    logger.info("Application ready to accept requests")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown cleanup - hard delete all sessions and chat data"""
    logger.info("=" * 60)
    logger.info("SHUTDOWN: Clearing all chat data (prototype mode)")
    logger.info("=" * 60)
    try:
        from models.database import SessionLocal
        if SessionLocal is not None:
            db = SessionLocal()
            try:
                success = await session_service.clear_all_sessions(db)
                if success:
                    logger.info("=" * 60)
                    logger.info("✓ SHUTDOWN CLEANUP SUCCESS: All chat data cleared")
                    logger.info("=" * 60)
                else:
                    logger.error("=" * 60)
                    logger.error("✗ SHUTDOWN CLEANUP FAILED: Some data may remain")
                    logger.error("=" * 60)
            except Exception as e:
                logger.error(f"✗ SHUTDOWN CLEANUP ERROR: Could not clear chat data: {e}", exc_info=True)
            finally:
                db.close()
        else:
            logger.warning("Database not available - skipping shutdown cleanup")
    except Exception as e:
        logger.error(f"✗ SHUTDOWN CLEANUP SKIPPED: {e}", exc_info=True)
    
    logger.info("Shutting down...")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": settings.app_name,
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Detailed health check with service status"""
    from models.database import engine
    from services.emotion_service import _classifier
    from services.vectorstore_service import vectorstore_service
    
    db_status = "disconnected"
    if engine is not None:
        try:
            from sqlalchemy import text
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_status = "connected"
        except Exception:
            db_status = "disconnected"
    
    emotion_status = "loaded" if _classifier is not None else "not_loaded"
    
    vectorstore_status = "not_ready"
    try:
        if vectorstore_service and hasattr(vectorstore_service, 'store') and hasattr(vectorstore_service.store, 'index'):
            vectorstore_status = "ready"
    except:
        pass
    
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "startup_cleanup_complete": _startup_cleanup_complete,
        "services": {
            "database": db_status,
            "emotion_model": emotion_status,
            "vectorstore": vectorstore_status,
            "groq_llm": "ready",
            "openai_api": "ready"
        },
        "active_websockets": len(manager.active_connections)
    }


@app.post("/v1/chat/send", response_model=SendMessageResponse)
async def send_message(
    request: SendMessageRequest,
    db: Session = Depends(get_db)
):
    """
    Send a chat message
    
    The actual response will be streamed via WebSocket
    This endpoint just acknowledges receipt
    """
    try:
        message_id = str(uuid.uuid4())
        
        logger.info(f"Received message for session {request.session_id}")
        
        return SendMessageResponse(
            message_id=message_id,
            session_id=request.session_id,
            status="processing"
        )
    
    except Exception as e:
        logger.error(f"Error processing message: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/v1/chat/ws")
async def websocket_endpoint(websocket: WebSocket, session_id: str, user_id: str = "anonymous"):
    """
    WebSocket endpoint for streaming chat responses
    
    Client sends: {"type": "message", "text": "...", "user_id": "..."}
    Server streams: {"type": "token|metadata|complete|error", "data": {...}}
    """
    # Wait for startup cleanup to complete before allowing session creation
    import asyncio
    max_wait = 30  # Maximum 30 seconds
    wait_time = 0
    while not _startup_cleanup_complete and wait_time < max_wait:
        await asyncio.sleep(0.5)
        wait_time += 0.5
    
    if not _startup_cleanup_complete:
        logger.warning("Startup cleanup not complete, but proceeding anyway")
    
    await manager.connect(session_id, websocket)
    
    try:
        # Get database session (handle case where DB might not be initialized)
        from models.database import SessionLocal
        
        history_list = []
        
        if SessionLocal is not None:
            try:
                db = SessionLocal()
                
                # Check/create session with limit enforcement
                # Force fresh timestamp by explicitly checking if session was just created
                session = session_service.create_or_update_session(session_id, user_id, db)
                
                if not session:
                    # Session limit reached
                    await websocket.send_json({
                        "type": "session_limit",
                        "data": {
                            "error": "Session limit reached",
                            "message": "You have reached the maximum of 3 active chats. Please delete an old chat to continue.",
                            "max_sessions": 3
                        }
                    })
                    db.close()
                    manager.disconnect(session_id)
                    return
                
                # Get conversation history for this session only
                conversation_history = db.query(Conversation).filter(
                    Conversation.session_id == session_id
                ).order_by(Conversation.timestamp.desc()).limit(
                    settings.max_conversation_history
                ).all()
                
                history_list = [
                    {
                        "sender": msg.sender,
                        "text": msg.text,
                        "timestamp": msg.timestamp.isoformat()
                    }
                    for msg in reversed(conversation_history)
                ]
                db.close()
            except Exception as db_error:
                logger.warning(f"Database error for session {session_id}: {db_error}, continuing without persistence")
                history_list = []
        else:
            logger.warning(f"Database not initialized for session {session_id}, continuing without persistence")
        
        # Track memory mode per session
        memory_mode = "buffer"  # Default memory mode
        
        # Send initial connection confirmation (with error handling)
        try:
            await websocket.send_json({
                "type": "system",
                "data": {"message": "Connected successfully"}
            })
        except Exception as e:
            logger.warning(f"Could not send connection confirmation: {e}")
            # Connection might have closed, exit gracefully
            manager.disconnect(session_id)
            return
        
        while True:
            # Receive message from client
            try:
                data = await websocket.receive_json()
            except Exception as e:
                # Client disconnected or connection error
                logger.info(f"WebSocket receive error for {session_id}: {e}")
                break
            
            if data.get("type") == "message":
                user_text = data.get("text", "").strip()
                
                if not user_text:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"error": "Empty message"}
                    })
                    continue
                
                # Check for chat commands
                if user_text.startswith("/"):
                    command_result = await handle_chat_command(
                        command=user_text,
                        session_id=session_id,
                        user_id=user_id,
                        memory_mode=memory_mode,
                        websocket=websocket
                    )
                    
                    if command_result.get("memory_mode"):
                        memory_mode = command_result["memory_mode"]
                    
                    if command_result.get("should_exit"):
                        break
                    
                    continue
                
                logger.info(f"Processing message from {session_id}: {user_text[:50]}...")
                
                # Reload conversation history from database before each message to ensure context is up-to-date
                try:
                    if SessionLocal is not None:
                        db = SessionLocal()
                        # Get conversation history for this session (excluding the current message being processed)
                        conversation_history = db.query(Conversation).filter(
                            Conversation.session_id == session_id
                        ).order_by(Conversation.timestamp.desc()).limit(
                            settings.max_conversation_history
                        ).all()
                        
                        # Convert to list format and reverse to chronological order
                        history_list = [
                            {
                                "sender": msg.sender,
                                "text": msg.text,
                                "timestamp": msg.timestamp.isoformat()
                            }
                            for msg in reversed(conversation_history)
                        ]
                        db.close()
                        logger.debug(f"Loaded {len(history_list)} messages from conversation history for context")
                    else:
                        logger.warning("Database not available, using in-memory history only")
                except Exception as db_error:
                    logger.warning(f"Error reloading conversation history: {db_error}, using existing history_list")
                
                # Run workflow and stream responses
                try:
                    async for event in workflow.run(
                        user_text=user_text,
                        session_id=session_id,
                        user_id=user_id,
                        conversation_history=history_list,
                        memory_mode=memory_mode
                    ):
                        try:
                            # Debug: Log complete events to verify metadata is being sent
                            if event.get("type") == "complete":
                                logger.debug(f"Complete event for {session_id}: has_metadata={bool(event.get('data', {}).get('metadata'))}")
                            
                            await websocket.send_json(event)
                        except (ClientDisconnected, WebSocketDisconnect, RuntimeError) as e:
                            # Client disconnected during streaming - this is normal
                            logger.info(f"Client disconnected during streaming for {session_id}: {e}")
                            break
                        except Exception as e:
                            # Other errors - log and break
                            logger.warning(f"Error sending event to {session_id}: {e}")
                            break
                    
                    # Note: Conversation history is reloaded from database before each message
                    # Messages are persisted in the workflow, so they'll be included in next reload
                except (ClientDisconnected, WebSocketDisconnect) as e:
                    # Client disconnected before or during workflow execution
                    logger.info(f"Client disconnected during workflow for {session_id}: {e}")
                    break
                except Exception as e:
                    # Other workflow errors
                    logger.error(f"Workflow error for {session_id}: {e}", exc_info=True)
                    try:
                        await websocket.send_json({
                            "type": "error",
                            "data": {"error": f"Processing error: {str(e)}"}
                        })
                    except:
                        # Client already disconnected
                        pass
            
            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    
    except (WebSocketDisconnect, ClientDisconnected) as e:
        manager.disconnect(session_id)
        logger.info(f"WebSocket disconnected normally: {session_id}")
    
    except Exception as e:
        # Only log as error if it's not a client disconnect
        if isinstance(e, (ClientDisconnected, WebSocketDisconnect)):
            logger.info(f"WebSocket disconnected: {session_id}")
        else:
            logger.error(f"WebSocket error for {session_id}: {e}", exc_info=True)
            try:
                await websocket.send_json({
                    "type": "error",
                    "data": {"error": str(e)}
                })
            except:
                pass
        manager.disconnect(session_id)


async def handle_chat_command(
    command: str,
    session_id: str,
    user_id: str,
    memory_mode: str,
    websocket: WebSocket
) -> Dict:
    """Handle chat commands"""
    command = command.strip().lower()
    result = {"memory_mode": memory_mode, "should_exit": False}
    
    if command == "/clear":
        # Clear conversation history and memory
        memory_service.clear_memory(session_id)
        db = next(get_db())
        try:
            db.query(Conversation).filter(
                Conversation.session_id == session_id
            ).delete()
            db.query(EmotionHistory).filter(
                EmotionHistory.session_id == session_id
            ).delete()
            db.commit()
        except Exception as e:
            logger.error(f"Error clearing session: {e}")
            db.rollback()
        finally:
            db.close()
        
        await websocket.send_json({
            "type": "system",
            "data": {"message": "Conversation history cleared."}
        })
    
    elif command.startswith("/mode "):
        mode = command.split()[1] if len(command.split()) > 1 else ""
        if mode in ["buffer", "summary", "none"]:
            result["memory_mode"] = mode
            await websocket.send_json({
                "type": "system",
                "data": {"message": f"Memory mode set to: {mode}"}
            })
        else:
            await websocket.send_json({
                "type": "error",
                "data": {"error": "Invalid mode. Use: /mode buffer, /mode summary, or /mode none"}
            })
    
    elif command == "/history":
        # Show recent conversation summary
        db = next(get_db())
        try:
            recent = db.query(Conversation).filter(
                Conversation.session_id == session_id
            ).order_by(Conversation.timestamp.desc()).limit(5).all()
            
            if recent:
                summary = f"Recent conversation ({len(recent)} messages):\n"
                for msg in reversed(recent):
                    summary += f"{msg.sender}: {msg.text[:50]}...\n"
            else:
                summary = "No conversation history."
            
            await websocket.send_json({
                "type": "system",
                "data": {"message": summary}
            })
        finally:
            db.close()
    
    elif command == "/emotions":
        # Show emotion timeline
        db = next(get_db())
        try:
            emotions = db.query(EmotionHistory).filter(
                EmotionHistory.session_id == session_id
            ).order_by(EmotionHistory.timestamp.desc()).limit(10).all()
            
            if emotions:
                timeline = "Emotion timeline:\n"
                for emo in reversed(emotions):
                    timeline += f"{emo.timestamp.strftime('%H:%M')} - {emo.emotion} ({emo.confidence:.2f})\n"
            else:
                timeline = "No emotion history."
            
            await websocket.send_json({
                "type": "system",
                "data": {"message": timeline}
            })
        finally:
            db.close()
    
    elif command == "/exit":
        result["should_exit"] = True
        await websocket.send_json({
            "type": "system",
            "data": {"message": "Goodbye!"}
        })
    
    else:
        await websocket.send_json({
            "type": "error",
            "data": {"error": f"Unknown command: {command}. Available: /clear, /mode, /history, /emotions, /exit"}
        })
    
    return result


@app.get("/v1/sessions/{session_id}/history", response_model=SessionHistoryResponse)
async def get_session_history(
    session_id: str,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get conversation history for a session"""
    try:
        messages = db.query(Conversation).filter(
            Conversation.session_id == session_id
        ).order_by(Conversation.timestamp.desc()).limit(limit).all()
        
        chat_messages = []
        for msg in reversed(messages):
            metadata = None
            if msg.emotion_top:
                metadata = MessageMetadata(
                    emotion=EmotionData(
                        top=msg.emotion_top,
                        confidence=msg.emotion_confidence or 0.0,
                        probs=msg.emotion_probs or {}
                    )
                )
            
            chat_messages.append(ChatMessage(
                id=msg.id,
                session_id=msg.session_id,
                sender=msg.sender,
                text=msg.text,
                timestamp=msg.timestamp,
                metadata=metadata
            ))
        
        # Get emotion summary
        emotion_hist = db.query(EmotionHistory).filter(
            EmotionHistory.session_id == session_id
        ).all()
        
        emotion_summary = {}
        if emotion_hist:
            for entry in emotion_hist:
                emotion_summary[entry.emotion] = emotion_summary.get(entry.emotion, 0) + 1
        
        return SessionHistoryResponse(
            session_id=session_id,
            messages=chat_messages,
            emotion_summary=emotion_summary
        )
    
    except Exception as e:
        logger.error(f"Error fetching history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/v1/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user_id: str,
    db: Session = Depends(get_db)
):
    """Delete a session and all its data"""
    try:
        success = await session_service.delete_session(session_id, user_id, db)
        
        if not success:
            raise HTTPException(status_code=404, detail="Session not found or access denied")
        
        logger.info(f"Deleted session: {session_id}")
        return {"status": "deleted", "session_id": session_id}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/sessions/list")
async def list_user_sessions(
    user_id: str,
    db: Session = Depends(get_db)
):
    """List all active sessions for a user"""
    try:
        if db is None:
            logger.warning("Database not available for listing sessions")
            return {"sessions": [], "count": 0, "max_allowed": 3}
        
        sessions = session_service.get_user_sessions(user_id, db)
        
        session_list = []
        for session in sessions:
            # Verify session actually has data (double-check it's valid)
            # Get actual message count from conversations table
            actual_message_count = db.query(Conversation).filter(
                Conversation.session_id == session.session_id
            ).count()
            
            # Only include sessions that are truly active and belong to the user
            if session.user_identifier != user_id or not session.is_active:
                logger.warning(f"Skipping invalid session {session.session_id} (user mismatch or inactive)")
                continue
            
            # Get first message for preview
            first_msg = db.query(Conversation).filter(
                Conversation.session_id == session.session_id,
                Conversation.sender == "user"
            ).order_by(Conversation.timestamp).first()
            
            preview = first_msg.text[:50] + "..." if first_msg and len(first_msg.text) > 50 else (first_msg.text if first_msg else "New chat")
            
            # Use the most recent activity time (last_activity if it's newer than created_at, otherwise created_at)
            # This ensures we show the correct timestamp
            last_activity_time = session.last_activity if session.last_activity >= session.created_at else session.created_at
            
            # Use actual message count from database, not stored count
            # Ensure timestamps are in UTC format with 'Z' suffix for proper frontend parsing
            created_at_str = session.created_at.isoformat()
            last_activity_str = last_activity_time.isoformat()
            # Add 'Z' suffix if not present to indicate UTC
            if not created_at_str.endswith('Z') and '+' not in created_at_str:
                created_at_str += 'Z'
            if not last_activity_str.endswith('Z') and '+' not in last_activity_str:
                last_activity_str += 'Z'
            
            session_list.append({
                "session_id": session.session_id,
                "created_at": created_at_str,
                "last_activity": last_activity_str,  # Ensure we use the most recent time
                "message_count": actual_message_count,  # Use actual count from conversations
                "preview": preview
            })
        
        logger.debug(f"Listed {len(session_list)} sessions for user {user_id}")
        return {
            "sessions": session_list,
            "count": len(session_list),
            "max_allowed": 3
        }
    
    except Exception as e:
        logger.error(f"Error listing sessions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/sessions/check-limit")
async def check_session_limit(
    user_id: str,
    db: Session = Depends(get_db)
):
    """Check if user can create a new session"""
    try:
        can_create, error_message = session_service.can_create_session(user_id, db)
        
        sessions = session_service.get_user_sessions(user_id, db)
        
        return {
            "can_create": can_create,
            "error_message": error_message,
            "current_count": len(sessions),
            "max_allowed": 3
        }
    
    except Exception as e:
        logger.error(f"Error checking session limit: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/sessions/{session_id}/emotions")
async def get_session_emotions(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Get emotion history for a session"""
    try:
        emotions = db.query(EmotionHistory).filter(
            EmotionHistory.session_id == session_id
        ).order_by(EmotionHistory.timestamp).all()
        
        return {
            "session_id": session_id,
            "emotions": [
                {
                    "emotion": e.emotion,
                    "confidence": e.confidence,
                    "timestamp": e.timestamp.isoformat()
                }
                for e in emotions
            ]
        }
    
    except Exception as e:
        logger.error(f"Error fetching emotions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.backend_port,
        log_level=settings.log_level.lower()
    )

