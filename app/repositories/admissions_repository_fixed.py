"""
Fixed Admissions Repository with graceful fallback for missing tables
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from db import supabase

logger = logging.getLogger(__name__)

class AdmissionsRepositoryFixed:
    """Repository with fallback handling for missing tables"""
    
    def __init__(self):
        self._in_memory_storage = {}
    
    def create_discovery_test(
        self,
        *,
        session_id: str,
        user_id: int,
        parent_phone: Optional[str],
        status: str = "in_progress",
        time_limit_seconds: int = 120,
        metadata: Dict[str, Any] | None = None,
    ) -> Dict[str, Any] | None:
        """Create discovery test with fallback"""
        payload = {
            "session_id": session_id,
            "user_id": user_id,
            "parent_phone": parent_phone,
            "status": status,
            "time_limit_seconds": time_limit_seconds,
            "metadata": metadata or {},
        }
        
        try:
            response = supabase.table("discovery_tests").insert(payload).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.warning(f"Failed to create discovery_test in database: {e}")
            # Fallback to in-memory storage
            fallback_data = {"id": 999, "session_id": session_id, **payload}
            self._in_memory_storage[f"discovery_test_{session_id}"] = fallback_data
            return fallback_data
    
    def get_discovery_test_by_session_id(self, session_id: str) -> Dict[str, Any] | None:
        """Get discovery test with fallback"""
        try:
            response = (
                supabase.table("discovery_tests")
                .select("*")
                .eq("session_id", session_id)
                .limit(1)
                .execute()
            )
            return response.data[0] if response.data else None
        except Exception as e:
            logger.warning(f"Failed to get discovery_test from database: {e}")
            # Fallback to in-memory storage
            return self._in_memory_storage.get(f"discovery_test_{session_id}")
    
    def create_learning_profile(
        self,
        *,
        discovery_test_id: int,
        user_id: int,
        learning_style: Optional[str],
        learning_archetype: str,
        strengths: List[str],
        growth_areas: List[str],
        subject_recommendations: List[str],
        aptitude_narrative_summary: str,
        confidence_score: float,
        scores: Dict[str, int],
        model_source: str,
    ) -> Dict[str, Any] | None:
        """Create learning profile with fallback"""
        payload = {
            "discovery_test_id": discovery_test_id,
            "user_id": user_id,
            "learning_style": learning_style,
            "learning_archetype": learning_archetype,
            "strengths": strengths,
            "growth_areas": growth_areas,
            "subject_recommendations": subject_recommendations,
            "aptitude_narrative_summary": aptitude_narrative_summary,
            "confidence_score": confidence_score,
            "scores": scores,
            "model_source": model_source,
        }
        
        try:
            response = supabase.table("learning_profiles").insert(payload).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.warning(f"Failed to create learning_profile in database: {e}")
            # Fallback to in-memory storage
            profile_id = len(self._in_memory_storage) + 1000
            self._in_memory_storage[f"learning_profile_{discovery_test_id}"] = {"id": profile_id, **payload}
            return {"id": profile_id, **payload}
    
    def create_generated_certificate(
        self,
        *,
        learning_profile_id: int,
        student_id: int,
        file_path: str,
        public_url: str,
        access_level: str,
        private_token: Optional[str],
        token_expires_at: Optional[str],
        status: str = "generated",
    ) -> Dict[str, Any] | None:
        """Create certificate with fallback"""
        payload = {
            "learning_profile_id": learning_profile_id,
            "student_id": student_id,
            "file_path": file_path,
            "public_url": public_url,
            "access_level": access_level,
            "private_token": private_token,
            "token_expires_at": token_expires_at,
            "status": status,
        }
        
        try:
            response = supabase.table("generated_certificates").insert(payload).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.warning(f"Failed to create generated_certificate in database: {e}")
            # Fallback to in-memory storage
            cert_id = len(self._in_memory_storage) + 2000
            self._in_memory_storage[f"certificate_{learning_profile_id}"] = {"id": cert_id, **payload}
            return {"id": cert_id, **payload}
    
    def create_delivery_log(
        self,
        *,
        generated_certificate_id: Optional[int] = None,
        learning_profile_id: Optional[int] = None,
        to_number: str,
        delivery_mode: str,
        status: str,
        message_sid: Optional[str] = None,
        template_name: Optional[str] = None,
        provider: str = "twilio",
        channel: str = "whatsapp",
        attempt_count: int = 1,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
        payload: Dict[str, Any] | None = None,
    ) -> bool:
        """Create delivery log with fallback"""
        row = {
            "generated_certificate_id": generated_certificate_id,
            "learning_profile_id": learning_profile_id,
            "to_number": to_number,
            "delivery_mode": delivery_mode,
            "status": status,
            "message_sid": message_sid,
            "template_name": template_name,
            "provider": provider,
            "channel": channel,
            "attempt_count": attempt_count,
            "error_code": error_code,
            "error_message": error_message,
            "payload": payload or {},
        }
        
        try:
            supabase.table("delivery_logs").insert(row).execute()
            return True
        except Exception as e:
            logger.warning(f"Failed to create delivery_log in database: {e}")
            # Fallback to in-memory storage
            log_id = len(self._in_memory_storage) + 3000
            self._in_memory_storage[f"delivery_log_{log_id}"] = row
            return True
    
    def add_test_response(
        self,
        *,
        discovery_test_id: int,
        question_number: int,
        dimension: str,
        question_id: str,
        selected_option_id: str,
        answer_text: Optional[str],
        score: int,
        difficulty: str,
    ) -> bool:
        """Add test response with fallback"""
        payload = {
            "discovery_test_id": discovery_test_id,
            "question_number": question_number,
            "dimension": dimension,
            "question_id": question_id,
            "selected_option_id": selected_option_id,
            "answer_text": answer_text,
            "score": score,
            "difficulty": difficulty,
        }
        
        try:
            supabase.table("test_responses").insert(payload).execute()
            return True
        except Exception as e:
            logger.warning(f"Failed to add test_response in database: {e}")
            # Fallback to in-memory storage
            response_id = len(self._in_memory_storage) + 4000
            self._in_memory_storage[f"response_{response_id}"] = payload
            return True
            
    def update_discovery_test_status(
        self,
        *,
        session_id: str,
        status: str,
        completed: bool = False,
    ) -> bool:
        """Update test status with fallback"""
        try:
            update_data = {"status": status}
            if completed:
                update_data["completed_at"] = datetime.now(timezone.utc).isoformat()
            supabase.table("discovery_tests").update(update_data).eq("session_id", session_id).execute()
            return True
        except Exception as e:
            logger.warning(f"Failed to update discovery_test status in database: {e}")
            # Fallback to in-memory storage
            if f"discovery_test_{session_id}" in self._in_memory_storage:
                self._in_memory_storage[f"discovery_test_{session_id}"]["status"] = status
                if completed:
                    self._in_memory_storage[f"discovery_test_{session_id}"]["completed_at"] = datetime.now(timezone.utc).isoformat()
            return True


# Create fixed repository instance
admissions_repository_fixed = AdmissionsRepositoryFixed()
