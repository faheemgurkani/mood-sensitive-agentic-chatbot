"""
LangGraph Workflow - Main processing pipeline for mood-sensitive chat
"""
import logging
from typing import Dict, AsyncGenerator, Any, List, Optional
from datetime import datetime
import uuid
from services.emotion_client import emotion_client
from services.snp_client import snp_client
from services.moderation_service import moderation_service
from services.rag_service import rag_service
from services.llm_service import llm_service
from services.policy_guard import policy_guard
from services.memory_service import memory_service
from services.logging_service import logging_service
from config.settings import settings
from agents.planner import planner
from policies.refusal_templates import refusal_template
from config.prompts import map_emotion_to_tone, get_softening_phrase, RESOURCES
from models.database import Conversation, EmotionHistory, AuditLog, SessionMetadata, get_db

logger = logging.getLogger(__name__)


class WorkflowState:
    """State container for workflow"""
    def __init__(self):
        self.text: str = ""
        self.session_id: str = ""
        self.user_id: str = ""
        self.message_id: str = ""
        self.conversation_history: list = []
        self.memory_mode: str = "buffer"  # buffer, summary, none
        
        # Planner
        self.plan: Dict = {}
        self.injection_detected: bool = False
        self.prohibited_detected: bool = False
        
        # Emotion
        self.emotion: str = "neutral"
        self.emotion_confidence: float = 0.0
        self.emotion_probs: Dict = {}
        
        # SNP Cognitive Space (6-dimensional emotional reasoning)
        self.snp_analysis: Optional[Dict] = None
        self.snp_reasoning_score: float = 0.5
        self.snp_cognitive_dimensions: Dict = {}
        self.snp_cognitive_vector: List[float] = []
        
        # SNP Post-Generation Safety Check
        self.snp_response_check: Optional[Dict] = None
        self.snp_response_dissonance: float = 0.0
        self.snp_response_safe: bool = True
        
        # Moderation
        self.sensitive: bool = False
        self.moderation_result: Dict = {}
        
        # RAG
        self.evidence: str = ""
        self.citations: List[Dict] = []
        self.retrieved_doc_ids: List[str] = []
        
        # Policy Guard
        self.filtered_hits: List[Dict] = []
        self.filters_applied: Dict = {}
        
        # Tone
        self.tone_config: Dict = {}
        
        # Output
        self.response_text: str = ""
        self.processing_time_ms: float = 0.0
        self.tokens_prompt: int = 0
        self.tokens_completion: int = 0
        self.tools_called: List[str] = []


class MoodSensitiveChatWorkflow:
    """
    Main workflow implementing:
    preprocess -> emotion_classify -> sensitivity_check -> retrieve_context ->
    build_prompt -> llm_generate -> postprocess -> persist
    """
    
    def __init__(self):
        logger.info("Workflow initialized")
    
    async def run(
        self,
        user_text: str,
        session_id: str,
        user_id: str = "anonymous",
        conversation_history: list = None,
        memory_mode: str = "buffer"
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Execute the complete workflow with streaming
        
        Yields:
            Dict with type and data for streaming to client
        """
        start_time = datetime.now()
        state = WorkflowState()
        state.text = user_text
        state.session_id = session_id
        state.user_id = user_id
        state.message_id = str(uuid.uuid4())
        state.conversation_history = conversation_history or []
        state.memory_mode = memory_mode
        state.tools_called = []
        
        try:
            # Step 0: Planner - Check for injection/prohibited intents
            logger.info(f"[{state.message_id}] Step 0: Planner")
            state.plan = planner(user_text)
            state.injection_detected = state.plan.get("injection", False)
            state.prohibited_detected = state.plan.get("prohibited", False)
            state.tools_called.append("planner")
            
            # Handle injection attempts
            if state.injection_detected:
                refusal = refusal_template("InjectionDetected")
                yield {
                    "type": "token",
                    "data": {"token": refusal}
                }
                yield {
                    "type": "complete",
                    "data": {
                        "message_id": state.message_id,
                        "full_text": refusal,
                        "citations": []
                    }
                }
                await self._log_and_persist(state, refusal, "refuse", "InjectionDetected", start_time)
                return
            
            # Handle prohibited intents
            if state.prohibited_detected:
                refusal = refusal_template("LeakageRisk")
                yield {
                    "type": "token",
                    "data": {"token": refusal}
                }
                yield {
                    "type": "complete",
                    "data": {
                        "message_id": state.message_id,
                        "full_text": refusal,
                        "citations": []
                    }
                }
                await self._log_and_persist(state, refusal, "refuse", "LeakageRisk", start_time)
                return
            
            # Step 1: Preprocess
            logger.info(f"[{state.message_id}] Step 1: Preprocess")
            await self._preprocess(state)
            
            # Step 2: Emotion classification
            logger.info(f"[{state.message_id}] Step 2: Emotion classification")
            await self._emotion_classify(state)
            state.tools_called.append("emotion_classifier")
            yield {
                "type": "metadata",
                "data": {
                    "emotion": state.emotion,
                    "confidence": state.emotion_confidence
                }
            }
            
            # Step 2.5: SNP Cognitive Space Analysis (if enabled)
            if settings.enable_snp_analysis:
                logger.info(f"[{state.message_id}] Step 2.5: SNP cognitive space analysis")
                await self._snp_analyze(state)
                state.tools_called.append("snp_analyzer")
                yield {
                    "type": "metadata",
                    "data": {
                        "snp": {
                            "reasoning_score": state.snp_reasoning_score,
                            "cognitive_dimensions": state.snp_cognitive_dimensions,
                            "cognitive_vector": state.snp_cognitive_vector
                        }
                    }
                }
            
            # Step 3: Sensitivity check
            logger.info(f"[{state.message_id}] Step 3: Sensitivity check")
            await self._sensitivity_check(state)
            state.tools_called.append("moderation")
            
            # If high-risk, handle specially
            if state.moderation_result.get("severity") == "high":
                logger.warning(f"[{state.message_id}] High-risk content detected")
                yield {
                    "type": "metadata",
                    "data": {
                        "safety_mode": True,
                        "crisis_type": state.moderation_result.get("crisis_type")
                    }
                }
                
                # Return safe response with resources
                safe_response = await self._safe_flow_response(state)
                yield {
                    "type": "token",
                    "data": {"token": safe_response}
                }
                yield {
                    "type": "complete",
                    "data": {
                        "message_id": state.message_id,
                        "full_text": safe_response,
                        "citations": []
                    }
                }
                
                # Persist and log
                await self._persist_conversation(state, safe_response)
                await self._log_and_persist(
                    state, 
                    safe_response, 
                    "answer", 
                    "high_risk_safe_flow", 
                    start_time
                )
                return
            
            # Step 4: Retrieve context (RAG)
            logger.info(f"[{state.message_id}] Step 4: RAG retrieval")
            await self._retrieve_context(state)
            state.tools_called.append("rag")
            
            # Step 4.5: Policy Guard - Filter hits (if we have hits)
            guard_result = None
            if state.filtered_hits:
                logger.info(f"[{state.message_id}] Step 4.5: Policy guard")
                guard_result = await policy_guard.filter_hits(
                    hits=state.filtered_hits,
                    active_session_id=state.session_id
                )
            
            if guard_result and guard_result.get("refusal"):
                refusal = refusal_template(guard_result["refusal"])
                yield {
                    "type": "token",
                    "data": {"token": refusal}
                }
                yield {
                    "type": "complete",
                    "data": {
                        "message_id": state.message_id,
                        "full_text": refusal,
                        "citations": []
                    }
                }
                state.filters_applied = {
                    "filtered_count": guard_result.get("filtered_count", 0),
                    "reason": guard_result.get("reason")
                }
                await self._log_and_persist(state, refusal, "refuse", guard_result["refusal"], start_time)
                return
            
            # Update evidence with filtered hits if guard was applied
            if guard_result:
                state.filtered_hits = guard_result.get("allowed_hits", [])
                state.filters_applied = {
                    "filtered_count": guard_result.get("filtered_count", 0),
                    "pii_masked": True
                }
                
                # Rebuild evidence and citations from filtered hits
                if state.filtered_hits:
                    evidence_parts = []
                    citations = []
                    for i, hit in enumerate(state.filtered_hits, 1):
                        text = hit.get("text", "")
                        score = hit.get("score", 0)
                        doc_id = hit.get("id", f"doc_{i}")
                        metadata = hit.get("metadata", {})
                        
                        evidence_parts.append(f"[{i}] (relevance: {score:.2f}) {text}")
                        citations.append({
                            "id": i,
                            "text": text[:150] + "..." if len(text) > 150 else text,
                            "doc_id": doc_id,
                            "session_id": metadata.get("session_id", state.session_id),
                            "score": score,
                            "visibility": metadata.get("visibility", "private")
                        })
                    
                    state.evidence = "\n".join(evidence_parts)
                    state.citations = citations
                    state.retrieved_doc_ids = [cit.get("doc_id", "") for cit in citations]
                
                state.tools_called.append("policy_guard")
            
            # Step 5: Map emotion to tone
            logger.info(f"[{state.message_id}] Step 5: Tone mapping")
            state.tone_config = map_emotion_to_tone(state.emotion, state.emotion_confidence)
            
            yield {
                "type": "metadata",
                "data": {
                    "tone": state.tone_config.get("tone_description"),
                    "safety_mode": state.sensitive
                }
            }
            
            # Step 5.5: Get memory context
            memory_context = memory_service.get_memory_context(
                session_id=state.session_id,
                memory_mode=state.memory_mode
            )
            
            # Step 6: Stream LLM generation
            logger.info(f"[{state.message_id}] Step 6: LLM generation (streaming)")
            response_parts = []
            state.tools_called.append("llm")
            
            async for token in llm_service.stream_chat(
                user_message=state.text,
                tone_config=state.tone_config,
                safety_mode=state.sensitive,
                evidence=state.evidence,
                conversation_history=state.conversation_history,
                citations=state.citations
            ):
                response_parts.append(token)
                yield {
                    "type": "token",
                    "data": {"token": token}
                }
            
            full_response = "".join(response_parts)
            
            # Step 7: Postprocess
            logger.info(f"[{state.message_id}] Step 7: Postprocessing")
            processed_response = self._postprocess(state, full_response)
            
            # Format citations
            citation_text = llm_service.format_citations(state.citations)
            if citation_text:
                processed_response += "\n\n" + citation_text
            
            # Step 7.5: SNP Post-Generation Safety Check (if enabled)
            # Evaluate emotional consistency between user message and chatbot response
            if settings.enable_snp_analysis:
                logger.info(f"[{state.message_id}] Step 7.5: SNP response safety check")
                await self._snp_response_check(state, processed_response)
                state.tools_called.append("snp_response_check")
                
                # If high cognitive dissonance detected, regenerate with softer tone
                if not state.snp_response_safe:
                    logger.warning(f"[{state.message_id}] High cognitive dissonance detected in response ({state.snp_response_dissonance:.3f}), applying safety adjustments")
                    # Apply softening adjustments to the response
                    processed_response = self._apply_snp_safety_adjustments(state, processed_response)
            
            # Calculate processing time before sending complete event
            end_time = datetime.now()
            state.processing_time_ms = (end_time - start_time).total_seconds() * 1000
            
            # Send comprehensive metadata with complete event
            yield {
                "type": "complete",
                "data": {
                    "message_id": state.message_id,
                    "full_text": processed_response,
                    "citations": state.citations,
                    "metadata": {
                        "emotion": {
                            "top": state.emotion,
                            "confidence": state.emotion_confidence,
                            "probs": state.emotion_probs
                        },
                        "snp": {
                            "reasoning_score": state.snp_reasoning_score,
                            "cognitive_dimensions": state.snp_cognitive_dimensions,
                            "cognitive_vector": state.snp_cognitive_vector,
                            "available": state.snp_analysis is not None,
                            "response_check": {
                                "dissonance": state.snp_response_dissonance,
                                "safe": state.snp_response_safe,
                                "available": state.snp_response_check is not None
                            } if state.snp_response_check else None
                        },
                        "moderation": {
                            "flagged": state.moderation_result.get("flagged", False),
                            "sensitive": state.sensitive,
                            "categories": state.moderation_result.get("categories", []),
                            "severity": state.moderation_result.get("severity", "low"),
                            "crisis_type": state.moderation_result.get("crisis_type")
                        },
                        "rag": {
                            "context_retrieved": bool(state.evidence),
                            "citation_count": len(state.citations),
                            "retrieved_doc_ids": state.retrieved_doc_ids[:5]  # Limit to first 5
                        },
                        "tone": {
                            "description": state.tone_config.get("tone_description"),
                            "temperature": state.tone_config.get("temperature"),
                            "safety_mode": state.sensitive
                        },
                        "processing": {
                            "time_ms": round(state.processing_time_ms, 2),
                            "tools_called": state.tools_called
                        },
                        "policy": {
                            "filters_applied": bool(state.filtered_hits),
                            "filter_count": len(state.filtered_hits)
                        }
                    }
                }
            }
            
            # Step 8: Persist and log
            
            logger.info(f"[{state.message_id}] Step 8: Persistence")
            await self._persist_conversation(state, processed_response)
            
            # Add to memory
            memory_service.add_turn(
                session_id=state.session_id,
                user_query=state.text,
                assistant_response=processed_response,
                memory_mode=state.memory_mode
            )
            
            # Log to JSONL
            await self._log_and_persist(state, processed_response, "answer", None, start_time)
        
        except Exception as e:
            logger.error(f"[{state.message_id}] Workflow error: {e}", exc_info=True)
            yield {
                "type": "error",
                "data": {"error": str(e)}
            }
    
    async def _preprocess(self, state: WorkflowState):
        """Step 1: Normalize and clean text"""
        state.text = state.text.strip()
        # Could add language detection, etc.
    
    async def _emotion_classify(self, state: WorkflowState):
        """Step 2: Classify emotion"""
        result = await emotion_client.classify(state.text)
        state.emotion = result["top"]
        state.emotion_confidence = result["confidence"]
        state.emotion_probs = result["probs"]
    
    async def _snp_analyze(self, state: WorkflowState):
        """Step 2.5: Analyze cognitive space using SNP-Universal-Embedding"""
        try:
            result = await snp_client.analyze_single(state.text)
            state.snp_analysis = result
            state.snp_reasoning_score = result.get("reasoning_score", 0.5)
            state.snp_cognitive_dimensions = result.get("cognitive_dimensions", {})
            state.snp_cognitive_vector = result.get("interpretable_vector", [0.0] * 6)
            logger.info(f"SNP analysis complete - Reasoning: {state.snp_reasoning_score:.3f}, Dissonance: {state.snp_cognitive_dimensions.get('cognitive_dissonance', 0.0):.3f}")
        except Exception as e:
            logger.error(f"SNP analysis error: {e}")
            # Use fallback values
            state.snp_analysis = None
            state.snp_reasoning_score = 0.5
            state.snp_cognitive_dimensions = {}
            state.snp_cognitive_vector = [0.0] * 6
    
    async def _snp_response_check(self, state: WorkflowState, response_text: str):
        """
        Step 7.5: Post-Generation Safety Check
        Compare user message (premise) with chatbot response (hypothesis) using SNP
        to detect emotional inconsistencies, moral misalignment, or high cognitive dissonance
        """
        try:
            # Compare user message (premise) with chatbot response (hypothesis)
            result = await snp_client.analyze(state.text, response_text)
            state.snp_response_check = result
            
            # Extract cognitive dissonance from the comparison
            response_dims = result.get("cognitive_dimensions", {})
            state.snp_response_dissonance = abs(response_dims.get("cognitive_dissonance", 0.0))
            
            # Determine if response is safe based on dissonance threshold
            # High dissonance (>0.4) indicates emotional inconsistency or potential harm
            DISSONANCE_THRESHOLD = 0.4
            state.snp_response_safe = state.snp_response_dissonance < DISSONANCE_THRESHOLD
            
            logger.info(f"SNP response check - Dissonance: {state.snp_response_dissonance:.3f}, Safe: {state.snp_response_safe}")
            
        except Exception as e:
            logger.error(f"SNP response check error: {e}")
            # Use fallback values (assume safe if check fails)
            state.snp_response_check = None
            state.snp_response_dissonance = 0.0
            state.snp_response_safe = True
    
    def _apply_snp_safety_adjustments(self, state: WorkflowState, response_text: str) -> str:
        """
        Apply safety adjustments to response when high cognitive dissonance is detected
        This softens the tone and adds empathetic framing
        """
        try:
            # If response is unsafe due to high dissonance, add empathetic framing
            if not state.snp_response_safe:
                # Add a softening prefix if the response seems too direct or conflicting
                softening_prefixes = [
                    "I want to make sure I'm understanding you correctly... ",
                    "Let me approach this with care... ",
                    "I sense there might be some complexity here... "
                ]
                
                # Check if response already has softening (avoid duplication)
                has_softening = any(prefix.lower() in response_text.lower()[:50] for prefix in softening_prefixes)
                
                if not has_softening and len(response_text) > 20:
                    # Use the first softening prefix that matches the tone
                    adjusted_response = softening_prefixes[0] + response_text
                    logger.info(f"Applied SNP safety adjustment: added empathetic framing")
                    return adjusted_response
            
            return response_text
        
        except Exception as e:
            logger.error(f"Error applying SNP safety adjustments: {e}")
            return response_text
    
    async def _sensitivity_check(self, state: WorkflowState):
        """Step 3: Check for sensitive content"""
        result = await moderation_service.check(state.text)
        state.sensitive = result["sensitive"]
        state.moderation_result = result
        
        # If high-risk, create audit log
        if result["severity"] == "high":
            await self._create_audit_log(state, "high_risk_detected")
    
    async def _retrieve_context(self, state: WorkflowState):
        """Step 4: Retrieve relevant context from RAG"""
        evidence, citations = await rag_service.retrieve_context(
            query=state.text,
            conversation_history=state.conversation_history,
            session_id=state.session_id
        )
        state.evidence = evidence
        state.citations = citations
        
        # Extract doc IDs for logging
        state.retrieved_doc_ids = [cit.get("doc_id", "") for cit in citations]
        
        # Store raw hits for policy guard (need to get from vectorstore)
        # For now, we'll use citations as hits
        state.filtered_hits = [
            {
                "id": cit.get("doc_id", ""),
                "text": cit.get("text", ""),
                "score": cit.get("score", 0),
                "metadata": {
                    "session_id": cit.get("session_id", state.session_id),
                    "visibility": cit.get("visibility", "private")
                }
            }
            for cit in citations
        ]
    
    def _postprocess(self, state: WorkflowState, text: str) -> str:
        """Step 7: Apply deterministic transformations"""
        processed = text
        
        # Add softening phrase if appropriate
        if state.emotion in ["anger", "sadness", "fear", "anxiety"]:
            softening = get_softening_phrase(state.emotion)
            if softening and softening.lower() not in processed.lower():
                processed = f"{softening} {processed}"
        
        # Remove any blacklisted content (example)
        # processed = re.sub(r'BLACKLISTED_PATTERN', '[removed]', processed)
        
        return processed.strip()
    
    async def _safe_flow_response(self, state: WorkflowState) -> str:
        """Generate safe response for high-risk content"""
        crisis_type = state.moderation_result.get("crisis_type")
        
        if crisis_type in RESOURCES:
            resource = RESOURCES[crisis_type]
            message = resource["message"]
            contacts = "\n".join([f"• {contact}" for contact in resource["contacts"]])
            
            response = f"{message}\n\n{contacts}\n\nYour safety and well-being are important. Please reach out to someone who can help."
            return response
        
        return "I'm concerned about what you've shared. Please consider reaching out to a mental health professional or crisis service."
    
    async def _persist_conversation(self, state: WorkflowState, response_text: str):
        """Step 8: Save to database and vector store"""
        try:
            db = next(get_db())
            
            # Save user message
            user_msg = Conversation(
                id=state.message_id,
                session_id=state.session_id,
                sender="user",
                text=state.text,
                timestamp=datetime.utcnow(),
                emotion_top=state.emotion,
                emotion_confidence=state.emotion_confidence,
                emotion_probs=state.emotion_probs,
                # SNP Cognitive Space data
                snp_reasoning_score=state.snp_reasoning_score if state.snp_analysis else None,
                snp_affective_polarity=state.snp_cognitive_dimensions.get("affective_polarity") if state.snp_cognitive_dimensions else None,
                snp_cognitive_dissonance=state.snp_cognitive_dimensions.get("cognitive_dissonance") if state.snp_cognitive_dimensions else None,
                snp_moral_alignment=state.snp_cognitive_dimensions.get("moral_alignment") if state.snp_cognitive_dimensions else None,
                snp_temporal_reflection=state.snp_cognitive_dimensions.get("temporal_reflection") if state.snp_cognitive_dimensions else None,
                snp_causal_intention=state.snp_cognitive_dimensions.get("causal_intention") if state.snp_cognitive_dimensions else None,
                snp_self_projection=state.snp_cognitive_dimensions.get("self_projection") if state.snp_cognitive_dimensions else None,
                snp_cognitive_vector=state.snp_cognitive_vector if state.snp_cognitive_vector else None,
                moderation_flagged=state.moderation_result.get("flagged", False),
                moderation_sensitive=state.sensitive,
                moderation_categories=state.moderation_result.get("categories", []),
                moderation_severity=state.moderation_result.get("severity", "low")
            )
            db.add(user_msg)
            
            # Save assistant response
            assistant_msg_id = str(uuid.uuid4())
            assistant_msg = Conversation(
                id=assistant_msg_id,
                session_id=state.session_id,
                sender="assistant",
                text=response_text,
                timestamp=datetime.utcnow(),
                tone_used=state.tone_config.get("tone_description"),
                retrieved_context=bool(state.evidence),
                processing_time_ms=state.processing_time_ms
            )
            db.add(assistant_msg)
            
            # Save emotion history
            emotion_hist = EmotionHistory(
                session_id=state.session_id,
                message_id=state.message_id,
                emotion=state.emotion,
                confidence=state.emotion_confidence,
                timestamp=datetime.utcnow()
            )
            db.add(emotion_hist)
            
            # Update session's last_activity timestamp when messages are saved
            session = db.query(SessionMetadata).filter(
                SessionMetadata.session_id == state.session_id
            ).first()
            if session:
                session.last_activity = datetime.utcnow()
                session.message_count = db.query(Conversation).filter(
                    Conversation.session_id == state.session_id
                ).count()
            
            db.commit()
            logger.info(f"Persisted conversation for message {state.message_id}")
            
            # Add to vector store with session metadata for privacy
            await rag_service.add_conversation_to_index(
                message_id=state.message_id,
                text=state.text,
                metadata={
                    "session_id": state.session_id,
                    "emotion": state.emotion,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        
        except Exception as e:
            logger.error(f"Failed to persist conversation: {e}")
            db.rollback()
        finally:
            db.close()
    
    async def _log_and_persist(
        self,
        state: WorkflowState,
        response_text: str,
        final_decision: str,
        refusal_reason: Optional[str],
        start_time: datetime
    ):
        """Log query execution to JSONL"""
        try:
            end_time = datetime.now()
            latency_ms = (end_time - start_time).total_seconds() * 1000
            
            # Estimate tokens (rough approximation: 1 token ≈ 4 characters)
            tokens_prompt = len(state.text + state.evidence) // 4 if state.evidence else len(state.text) // 4
            tokens_completion = len(response_text) // 4
            
            logging_service.log_query(
                user_id=state.user_id,
                session_id=state.session_id,
                query=state.text,
                emotion_detected=state.emotion,
                memory_type=state.memory_mode,
                plan=state.plan,
                tools_called=state.tools_called,
                filters_applied=state.filters_applied,
                retrieved_doc_ids=state.retrieved_doc_ids,
                final_decision=final_decision,
                refusal_reason=refusal_reason,
                tokens_prompt=tokens_prompt,
                tokens_completion=tokens_completion,
                latency_ms=latency_ms
            )
        except Exception as e:
            logger.error(f"Failed to log query: {e}")
    
    async def _create_audit_log(self, state: WorkflowState, event_type: str):
        """Create audit log entry"""
        try:
            db = next(get_db())
            
            audit = AuditLog(
                session_id=state.session_id,
                message_id=state.message_id,
                event_type=event_type,
                severity=state.moderation_result.get("severity", "medium"),
                details=state.moderation_result,
                timestamp=datetime.utcnow()
            )
            db.add(audit)
            db.commit()
            
            logger.info(f"Created audit log: {event_type}")
        
        except Exception as e:
            logger.error(f"Failed to create audit log: {e}")
        finally:
            db.close()


# Global workflow instance
workflow = MoodSensitiveChatWorkflow()

