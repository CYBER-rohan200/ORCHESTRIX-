import logging
from typing import Any

from app.agents.pdf_agent import generate_pdf
from app.agents.data_agent import get_parent_phone
from app.agents.learning_dna_agent import generate_learning_dna_profile
from whatsapp_service import send_whatsapp_media

logger = logging.getLogger(__name__)


def run_discovery_test(discovery_payload: dict[str, Any]) -> dict[str, Any]:
    """
    Validate and normalize the 5-question discovery test payload.
    Expected shape:
      {
        "answers": [{"question_id": "...", "answer": "..."} x 5],
        "parent_phone": "+91..."
      }
    """
    answers = discovery_payload.get("answers", [])
    if not isinstance(answers, list) or len(answers) != 5:
        raise ValueError("Discovery test must include exactly 5 answers.")

    normalized_answers: list[dict[str, str]] = []
    for idx, item in enumerate(answers, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Answer {idx} must be an object.")
        answer_text = str(item.get("answer", "")).strip()
        if not answer_text:
            raise ValueError(f"Answer {idx} cannot be empty.")
        normalized_answers.append(
            {
                "question_id": str(item.get("question_id", f"Q{idx}")),
                "answer": answer_text,
            }
        )

    parent_phone = discovery_payload.get("parent_phone")
    return {
        "answers": normalized_answers,
        "parent_phone": parent_phone,
        "total_questions": len(normalized_answers),
    }


def analyze_discovery_profile(discovery_result: dict[str, Any]) -> dict[str, Any]:
    """Generate Learning DNA profile using dedicated AI analysis agent."""
    return generate_learning_dna_profile(discovery_result)


def generate_admissions_pdf(
    student_id: int,
    profile: dict[str, Any],
    test_mode: bool = False,
    mock_pdf_path: str | None = None,
) -> str:
    """
    Reuse existing PDF pipeline to avoid architectural rewrite.
    In test mode, returns a deterministic path without side effects.
    """
    if test_mode:
        return mock_pdf_path or f"pdfs/admissions_report_{student_id}.pdf"

    file_path = generate_pdf(student_id)
    if not file_path:
        raise RuntimeError("Failed to generate admissions PDF.")

    logger.info("Admissions PDF generated", extra={"student_id": student_id, "profile": profile})
    return file_path


def deliver_admissions_pdf(
    student_id: int,
    pdf_url: str,
    parent_phone: str | None = None,
    test_mode: bool = False,
) -> dict[str, Any]:
    """
    Send admissions report link/media via existing WhatsApp service.
    """
    if test_mode:
        return {"success": True, "sid": "test-whatsapp-sid"}

    to_number = parent_phone or get_parent_phone(student_id)
    if not to_number:
        raise RuntimeError("Parent phone not found for admissions delivery.")

    result = send_whatsapp_media(to=to_number, file_url=pdf_url)
    if not result.get("success"):
        raise RuntimeError(result.get("error", "WhatsApp delivery failed."))
    return result
