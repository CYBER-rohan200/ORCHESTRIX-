import logging
from datetime import datetime, timezone
from typing import Any

from db import supabase

logger = logging.getLogger(__name__)


class AdmissionsRepository:
    def create_discovery_test(
        self,
        *,
        session_id: str,
        user_id: int,
        parent_phone: str | None,
        status: str = "in_progress",
        time_limit_seconds: int = 120,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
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
        except Exception:
            logger.exception("Failed to create discovery_test row")
            return None

    def get_discovery_test_by_session_id(self, session_id: str) -> dict[str, Any] | None:
        try:
            response = (
                supabase.table("discovery_tests")
                .select("*")
                .eq("session_id", session_id)
                .limit(1)
                .execute()
            )
            return response.data[0] if response.data else None
        except Exception:
            logger.exception("Failed to fetch discovery_test by session_id")
            return None

    def update_discovery_test_status(
        self,
        *,
        session_id: str,
        status: str,
        completed: bool = False,
    ) -> bool:
        payload: dict[str, Any] = {"status": status}
        if completed:
            payload["completed_at"] = datetime.now(tz=timezone.utc).isoformat()
        try:
            supabase.table("discovery_tests").update(payload).eq("session_id", session_id).execute()
            return True
        except Exception:
            logger.exception("Failed to update discovery_test status")
            return False

    def add_test_response(
        self,
        *,
        discovery_test_id: int,
        question_number: int,
        dimension: str,
        question_id: str,
        selected_option_id: str,
        answer_text: str | None,
        score: int,
        difficulty: str,
    ) -> bool:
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
        except Exception:
            logger.exception("Failed to create test_response row")
            return False

    def create_learning_profile(
        self,
        *,
        discovery_test_id: int,
        user_id: int,
        learning_style: str | None,
        learning_archetype: str,
        strengths: list[str],
        growth_areas: list[str],
        subject_recommendations: list[str],
        aptitude_narrative_summary: str,
        confidence_score: float,
        scores: dict[str, int],
        model_source: str,
    ) -> dict[str, Any] | None:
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
        except Exception:
            logger.exception("Failed to create learning_profile row")
            return None

    def create_generated_certificate(
        self,
        *,
        learning_profile_id: int,
        student_id: int,
        file_path: str,
        public_url: str,
        access_level: str,
        private_token: str | None,
        token_expires_at: str | None,
        status: str = "generated",
    ) -> dict[str, Any] | None:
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
        except Exception:
            logger.exception("Failed to create generated_certificate row")
            return None

    def create_delivery_log(
        self,
        *,
        generated_certificate_id: int | None,
        learning_profile_id: int | None,
        to_number: str,
        delivery_mode: str,
        status: str,
        message_sid: str | None = None,
        template_name: str | None = None,
        provider: str = "twilio",
        channel: str = "whatsapp",
        attempt_count: int = 1,
        error_code: str | None = None,
        error_message: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> bool:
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
        except Exception:
            logger.exception("Failed to create delivery_log row")
            return False


admissions_repository = AdmissionsRepository()
