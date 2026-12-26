"""
Integrated Admissions Kiosk Service

Production-ready orchestrator for the complete admissions kiosk workflow:
- Discovery test management
- Learning DNA profile generation
- Certificate creation and delivery
- WhatsApp integration
- Error handling and logging
- State management
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timezone

from app.services.discovery_test_service import discovery_test_service
from app.services.learning_dna_certificate_service import learning_dna_certificate_service
from app.agents.learning_dna_agent import generate_learning_dna_profile
from app.repositories.admissions_repository_fixed import admissions_repository_fixed as admissions_repository
from fastapi import Request
from whatsapp_service import send_certificate_delivery
from db import supabase

logger = logging.getLogger(__name__)


class KioskWorkflowStatus(Enum):
    """Kiosk workflow states"""
    INITIALIZED = "initialized"
    TEST_STARTED = "test_started"
    TEST_IN_PROGRESS = "test_in_progress"
    TEST_COMPLETED = "test_completed"
    PROFILE_GENERATED = "profile_generated"
    CERTIFICATE_GENERATED = "certificate_generated"
    DELIVERY_INITIATED = "delivery_initiated"
    DELIVERY_COMPLETED = "delivery_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DeliveryMode(Enum):
    """Certificate delivery options"""
    PUBLIC_LINK = "public"
    SECURE_LINK = "secure_link"
    MEDIA_ATTACHMENT = "media"


@dataclass
class KioskSession:
    """Complete kiosk session state"""
    session_id: str
    user_id: int
    student_name: str
    parent_phone: Optional[str]
    workflow_status: KioskWorkflowStatus
    discovery_session_id: Optional[str] = None
    learning_profile: Optional[Dict[str, Any]] = None
    certificate_data: Optional[Dict[str, Any]] = None
    delivery_data: Optional[Dict[str, Any]] = None
    error_log: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def update_status(self, new_status: KioskWorkflowStatus, message: Optional[str] = None):
        """Update workflow status with timestamp"""
        self.workflow_status = new_status
        self.updated_at = time.time()
        if message:
            self.metadata[f"status_{new_status.value}"] = {
                "message": message,
                "timestamp": self.updated_at
            }

    def add_error(self, error_message: str):
        """Add error to session error log"""
        self.error_log.append(f"[{datetime.now().isoformat()}] {error_message}")
        logger.error(f"Kiosk session {self.session_id} error: {error_message}")


class KioskWorkflowError(Exception):
    """Custom exception for kiosk workflow failures"""
    def __init__(self, message: str, session_id: str, error_code: str = "KIOSK_ERROR"):
        self.message = message
        self.session_id = session_id
        self.error_code = error_code
        super().__init__(self.message)


class AdmissionsKioskService:
    """
    Integrated service for managing the complete admissions kiosk workflow.
    
    This service orchestrates:
    1. Discovery test initialization and management
    2. Learning DNA profile generation
    3. Certificate creation
    4. WhatsApp delivery
    5. Error handling and recovery
    6. State persistence
    """
    
    def __init__(self):
        self._sessions: Dict[str, KioskSession] = {}
        self._cleanup_interval = 3600  # 1 hour
        self._session_timeout = 7200   # 2 hours
        
    def create_kiosk_session(
        self,
        user_id: int,
        student_name: str,
        parent_phone: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create a new kiosk session
        
        Args:
            user_id: Student ID
            student_name: Student's full name
            parent_phone: Parent's WhatsApp number
            metadata: Additional session metadata
            
        Returns:
            Session creation response with session_id
        """
        try:
            session_id = str(uuid.uuid4())
            session = KioskSession(
                session_id=session_id,
                user_id=user_id,
                student_name=student_name,
                parent_phone=parent_phone,
                workflow_status=KioskWorkflowStatus.INITIALIZED,
                metadata=metadata or {}
            )
            
            self._sessions[session_id] = session
            self._persist_session(session)
            
            logger.info(f"Created kiosk session {session_id} for user {user_id}")
            
            return {
                "success": True,
                "session_id": session_id,
                "status": session.workflow_status.value,
                "message": "Kiosk session initialized successfully"
            }
            
        except Exception as e:
            logger.exception("Failed to create kiosk session")
            raise KioskWorkflowError(
                f"Session creation failed: {str(e)}",
                session_id if 'session_id' in locals() else "unknown",
                "SESSION_CREATION_FAILED"
            )
    
    def start_discovery_test(self, session_id: str, subject: str = "Mixed") -> Dict[str, Any]:
        """
        Start the discovery test for a kiosk session
        
        Args:
            session_id: Kiosk session identifier
            
        Returns:
            Discovery test start response
        """
        session = self._get_session(session_id)
        
        try:
            # Start discovery test
            test_result = discovery_test_service.start_test(
                subject=subject,
                user_id=session.user_id,
                parent_phone=session.parent_phone
            )
            
            # Update session state
            session.discovery_session_id = test_result["session_id"]
            session.update_status(KioskWorkflowStatus.TEST_STARTED, "Discovery test initiated")
            
            self._persist_session(session)
            
            logger.info(f"Started discovery test for kiosk session {session_id}")
            
            return {
                "success": True,
                "discovery_session_id": test_result["session_id"],
                "kiosk_session_id": session_id,
                "status": session.workflow_status.value,
                "test_data": test_result
            }
            
        except Exception as e:
            session.add_error(f"Discovery test start failed: {str(e)}")
            session.update_status(KioskWorkflowStatus.FAILED, f"Test start failed: {str(e)}")
            raise KioskWorkflowError(
                f"Discovery test start failed: {str(e)}",
                session_id,
                "DISCOVERY_TEST_START_FAILED"
            )
    
    def submit_discovery_answer(
        self,
        session_id: str,
        question_id: str,
        selected_option_id: str
    ) -> Dict[str, Any]:
        """
        Submit an answer for the discovery test
        
        Args:
            session_id: Kiosk session identifier
            question_id: Question being answered
            selected_option_id: Selected option
            
        Returns:
            Answer submission response
        """
        session = self._get_session(session_id)
        
        if not session.discovery_session_id:
            raise KioskWorkflowError(
                "No active discovery test session",
                session_id,
                "NO_ACTIVE_TEST"
            )
        
        try:
            session.update_status(KioskWorkflowStatus.TEST_IN_PROGRESS, f"Answering question {question_id}")
            
            # Submit answer to discovery service
            result = discovery_test_service.submit_answer(
                session_id=session.discovery_session_id,
                question_id=question_id,
                selected_option_id=selected_option_id
            )
            
            # Check if test is completed
            if result.get("completed") or len(result.get("scores", {})) > 0:
                session.update_status(KioskWorkflowStatus.TEST_COMPLETED, "All questions answered")
                session.metadata["test_results"] = result
            
            self._persist_session(session)
            
            return {
                "success": True,
                "session_id": session_id,
                "test_completed": session.workflow_status == KioskWorkflowStatus.TEST_COMPLETED,
                "next_question": result,
                "results": result if session.workflow_status == KioskWorkflowStatus.TEST_COMPLETED else None
            }
            
        except Exception as e:
            session.add_error(f"Answer submission failed: {str(e)}")
            raise KioskWorkflowError(
                f"Answer submission failed: {str(e)}",
                session_id,
                "ANSWER_SUBMISSION_FAILED"
            )
    
    def generate_learning_profile(self, session_id: str) -> Dict[str, Any]:
        """
        Generate Learning DNA profile from completed test
        
        Args:
            session_id: Kiosk session identifier
            
        Returns:
            Learning profile generation response
        """
        session = self._get_session(session_id)
        
        if session.learning_profile:
            return dict(success=True,session_id=session_id,learning_profile=session.learning_profile,status=session.workflow_status.value)
        if session.workflow_status != KioskWorkflowStatus.TEST_COMPLETED:
            raise KioskWorkflowError(
                "Test must be completed before profile generation",
                session_id,
                "TEST_NOT_COMPLETED"
            )
        
        try:
            # Get session context from discovery test
            discovery_context = discovery_test_service.get_session_context(session.discovery_session_id)
            
            # Generate learning profile using AI agent
            result = discovery_context["final_result"]
            if result.get("review"):
                missed = [r["topic"] for r in result["review"] if not r["passed"]]
                valid = result["correct_count"]
                learning_profile = dict(learning_archetype=result["subject"]+" discovery",
                    strengths=result["strengths"] or ["No correct answers in this attempt."],
                    growth_areas=missed or ["Try the next level of difficulty."],
                    subject_recommendations=result["recommendations"],
                    aptitude_narrative_summary=f"{valid} of 5 correct in {result['completed_in_seconds']} seconds. Each topic reflects one question. Use this result for practice, not as a measure of overall aptitude.",
                    confidence_score=valid/5, score_label="Quiz accuracy")
            else:
                learning_profile = generate_learning_dna_profile(discovery_context)
            
            # Store profile in session
            session.learning_profile = learning_profile
            session.update_status(KioskWorkflowStatus.PROFILE_GENERATED, "Learning DNA profile created")
            
            # Persist to database
            discovery_row = admissions_repository.get_discovery_test_by_session_id(session.discovery_session_id)
            if discovery_row:
                admissions_repository.create_learning_profile(
                    discovery_test_id=discovery_row["id"],
                    user_id=session.user_id,
                    learning_style=learning_profile.get("learning_archetype"),
                    learning_archetype=learning_profile["learning_archetype"],
                    strengths=learning_profile["strengths"],
                    growth_areas=learning_profile["growth_areas"],
                    subject_recommendations=learning_profile["subject_recommendations"],
                    aptitude_narrative_summary=learning_profile["aptitude_narrative_summary"],
                    confidence_score=learning_profile["confidence_score"],
                    scores=discovery_context.get("final_result", {}).get("scores", {}),
                    model_source="kiosk_workflow"
                )
            
            self._persist_session(session)
            
            logger.info(f"Generated learning profile for kiosk session {session_id}")
            
            return {
                "success": True,
                "session_id": session_id,
                "learning_profile": learning_profile,
                "status": session.workflow_status.value
            }
            
        except Exception as e:
            session.add_error(f"Profile generation failed: {str(e)}")
            raise KioskWorkflowError(
                f"Learning profile generation failed: {str(e)}",
                session_id,
                "PROFILE_GENERATION_FAILED"
            )
    
    def generate_certificate(
        self,
        session_id: str,
        access_level: str = "public",
        expires_in_seconds: int = 3600,
        request: Request | None = None
    ) -> Dict[str, Any]:
        """
        Generate Learning DNA certificate
        
        Args:
            session_id: Kiosk session identifier
            access_level: Certificate access level (public/private)
            expires_in_seconds: Certificate expiration time
            
        Returns:
            Certificate generation response
        """
        session = self._get_session(session_id)
        
        if not session.learning_profile:
            raise KioskWorkflowError(
                "Learning profile must be generated before certificate creation",
                session_id,
                "NO_LEARNING_PROFILE"
            )
        
        try:
            # Get test scores
            discovery_context = discovery_test_service.get_session_context(session.discovery_session_id)
            scores = discovery_context.get("final_result", {}).get("scores", {})
            
            # Generate certificate
            cert_base_url = str(request.base_url).rstrip("/") if request else "http://localhost:8000"
            certificate_result = learning_dna_certificate_service.generate_certificate(
                student_id=session.user_id,
                student_name=session.student_name,
                learning_profile=session.learning_profile,
                scores=scores,
                ai_summary=session.learning_profile["aptitude_narrative_summary"],
                base_url=cert_base_url,
                access_level=access_level,
                expires_in_seconds=expires_in_seconds
            )
            
            # Store certificate data
            session.certificate_data = certificate_result
            session.update_status(KioskWorkflowStatus.CERTIFICATE_GENERATED, "Certificate created")
            
            self._persist_session(session)
            
            logger.info(f"Generated certificate for kiosk session {session_id}")
            
            return {
                "success": True,
                "session_id": session_id,
                "certificate": certificate_result,
                "status": session.workflow_status.value
            }
            
        except Exception as e:
            session.add_error(f"Certificate generation failed: {str(e)}")
            raise KioskWorkflowError(
                f"Certificate generation failed: {str(e)}",
                session_id,
                "CERTIFICATE_GENERATION_FAILED"
            )
    
    def deliver_certificate(
        self,
        session_id: str,
        delivery_mode: str = "secure_link",
        status_callback_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Deliver certificate via WhatsApp
        
        Args:
            session_id: Kiosk session identifier
            delivery_mode: Delivery method (secure_link/media)
            status_callback_url: WhatsApp status callback URL
            
        Returns:
            Delivery response
        """
        session = self._get_session(session_id)
        
        if not session.certificate_data:
            raise KioskWorkflowError(
                "Certificate must be generated before delivery",
                session_id,
                "NO_CERTIFICATE"
            )
        
        if not session.parent_phone:
            raise KioskWorkflowError(
                "Parent phone number required for WhatsApp delivery",
                session_id,
                "NO_PARENT_PHONE"
            )
        
        try:
            session.update_status(KioskWorkflowStatus.DELIVERY_INITIATED, "WhatsApp delivery started")
            
            # Send certificate via WhatsApp
            delivery_result = send_certificate_delivery(
                to=session.parent_phone,
                student_name=session.student_name,
                learning_archetype=session.learning_profile["learning_archetype"],
                delivery_mode=delivery_mode,
                file_url=session.certificate_data["download_url"],
                status_callback_url=status_callback_url or "http://localhost:8000/whatsapp-status-callback"
            )
            
            # Store delivery data
            session.delivery_data = delivery_result
            if delivery_result.get("success"):
                session.update_status(KioskWorkflowStatus.DELIVERY_INITIATED, "Submitted to Twilio")
            else:
                session.add_error("Twilio did not accept the certificate")
            
            # Log delivery
            self._log_delivery_event(session, delivery_result)
            
            self._persist_session(session)
            
            logger.info(f"Delivered certificate for kiosk session {session_id}")
            
            return {
                "success": True,
                "session_id": session_id,
                "delivery": delivery_result,
                "status": session.workflow_status.value
            }
            
        except Exception as e:
            session.add_error(f"Certificate delivery failed: {str(e)}")
            raise KioskWorkflowError(
                f"Certificate delivery failed: {str(e)}",
                session_id,
                "DELIVERY_FAILED"
            )
    
    def run_complete_workflow(
        self,
        user_id: int,
        student_name: str,
        parent_phone: Optional[str] = None,
        simulated_answers: Optional[List[str]] = None,
        delivery_mode: str = "secure_link",
        request: Request | None = None
    ) -> Dict[str, Any]:
        """
        Run the complete kiosk workflow end-to-end
        
        Args:
            user_id: Student ID
            student_name: Student's full name
            parent_phone: Parent's WhatsApp number
            simulated_answers: Optional pre-defined answers for testing
            delivery_mode: Certificate delivery method
            
        Returns:
            Complete workflow execution result
        """
        try:
            # 1. Create session
            session_result = self.create_kiosk_session(user_id, student_name, parent_phone)
            session_id = session_result["session_id"]
            
            # 2. Start discovery test
            test_result = self.start_discovery_test(session_id)
            discovery_session_id = test_result["discovery_session_id"]
            
            # 3. Submit answers (real or simulated)
            if simulated_answers:
                # Use simulated answers for testing/demo
                current_question = test_result.get("test_data", {}).get("current_question", {})
                for answer in simulated_answers[:5]:
                    question_id = current_question.get("question_id")
                    if not question_id:
                        break
                    submit_res = self.submit_discovery_answer(session_id, question_id, answer)
                    nq = submit_res.get("next_question") or {}
                    current_question = nq.get("current_question") or nq
            else:
                # In real implementation, answers come from frontend
                pass
            
            # 4. Generate learning profile
            profile_result = self.generate_learning_profile(session_id)
            
            # 5. Generate certificate
            certificate_result = self.generate_certificate(session_id, request=request)
            
            # 6. Deliver certificate
            delivery_result = self.deliver_certificate(session_id, delivery_mode)
            
            # Get final session state
            final_session = self._get_session(session_id)
            
            return {
                "success": True,
                "session_id": session_id,
                "workflow_completed": True,
                "final_status": final_session.workflow_status.value,
                "student_name": student_name,
                "learning_profile": profile_result["learning_profile"],
                "certificate": certificate_result["certificate"],
                "delivery": delivery_result["delivery"],
                "execution_time": time.time() - final_session.created_at
            }
            
        except Exception as e:
            logger.exception("Complete workflow execution failed")
            return {
                "success": False,
                "error": str(e),
                "session_id": session_id if 'session_id' in locals() else None,
                "workflow_completed": False
            }
    
    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status and state of a kiosk session"""
        session = self._get_session(session_id)
        
        return {
            "session_id": session_id,
            "user_id": session.user_id,
            "student_name": session.student_name,
            "workflow_status": session.workflow_status.value,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "has_discovery_session": bool(session.discovery_session_id),
            "has_learning_profile": bool(session.learning_profile),
            "has_certificate": bool(session.certificate_data),
            "has_delivery": bool(session.delivery_data),
            "error_count": len(session.error_log),
            "metadata": session.metadata
        }
    
    def get_delivery_logs(self, session_id: str) -> List[Dict[str, Any]]:
        """Get delivery logs for a session"""
        session = self._get_session(session_id)
        
        try:
            # Fetch from database
            response = supabase.table("delivery_logs").select("*").eq(
                "learning_profile_id", session.learning_profile.get("id") if session.learning_profile else None
            ).execute()
            
            return response.data or []
            
        except Exception as e:
            logger.warning(f"Failed to fetch delivery logs for session {session_id}: {str(e)}")
            return []
    
    def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions and return count of cleaned sessions"""
        current_time = time.time()
        expired_sessions = [
            sid for sid, session in self._sessions.items()
            if current_time - session.created_at > self._session_timeout
        ]
        
        for sid in expired_sessions:
            del self._sessions[sid]
            logger.info(f"Cleaned up expired kiosk session {sid}")
        
        return len(expired_sessions)
    
    # Private helper methods
    
    def _get_session(self, session_id: str) -> KioskSession:
        """Get session by ID with validation, falling back to database if not in memory"""
        session = self._sessions.get(session_id)
        if not session:
            try:
                res = supabase.table("kiosk_sessions").select("*").eq("session_id", session_id).execute()
                if res.data and len(res.data) > 0:
                    row = res.data[0]
                    session = KioskSession(
                        session_id=row["session_id"],
                        user_id=row["user_id"],
                        student_name=row["student_name"],
                        parent_phone=row.get("parent_phone"),
                        workflow_status=KioskWorkflowStatus(row.get("workflow_status", "initialized")),
                        discovery_session_id=row.get("discovery_session_id"),
                        learning_profile=row.get("learning_profile"),
                        certificate_data=row.get("certificate_data"),
                        delivery_data=row.get("delivery_data"),
                        error_log=row.get("error_log", []),
                        metadata=row.get("metadata", {}),
                        created_at=time.time(),
                        updated_at=time.time()
                    )
                    self._sessions[session_id] = session
                    return session
            except Exception as e:
                logger.warning(f"Failed to recover session from database: {e}")

            raise KioskWorkflowError(
                "Session not found",
                session_id,
                "SESSION_NOT_FOUND"
            )
        return session
    
    def _persist_session(self, session: KioskSession) -> None:
        """Persist session state to database"""
        try:
            payload = {
                "session_id": session.session_id,
                "user_id": session.user_id,
                "student_name": session.student_name,
                "parent_phone": session.parent_phone,
                "workflow_status": session.workflow_status.value,
                "discovery_session_id": session.discovery_session_id,
                "learning_profile": session.learning_profile,
                "certificate_data": session.certificate_data,
                "delivery_data": session.delivery_data,
                "error_log": session.error_log,
                "metadata": session.metadata,
                "created_at": datetime.fromtimestamp(session.created_at, tz=timezone.utc).isoformat(),
                "updated_at": datetime.fromtimestamp(session.updated_at, tz=timezone.utc).isoformat()
            }
            
            supabase.table("kiosk_sessions").upsert(payload,on_conflict="session_id").execute()
            
        except Exception as e:
            logger.warning(f"Failed to persist kiosk session {session.session_id}: {str(e)}")
    
    def _log_delivery_event(self, session: KioskSession, delivery_result: Dict[str, Any]) -> None:
        """Log delivery event to database"""
        try:
            admissions_repository.create_delivery_log(
                to_number=session.parent_phone,
                delivery_mode="whatsapp",
                status="queued" if delivery_result.get("success") else "failed",
                message_sid=delivery_result.get("sid"),
                template_name="certificate_delivery",
                payload=delivery_result
            )
        except Exception as e:
            logger.warning(f"Failed to log delivery event for session {session.session_id}: {str(e)}")


# Global service instance
admissions_kiosk_service = AdmissionsKioskService()

