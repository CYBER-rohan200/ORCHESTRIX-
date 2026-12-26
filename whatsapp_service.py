import os
import requests
import logging
import time
from typing import Any

from twilio.rest import Client
from dotenv import load_dotenv
from db import supabase
from app.repositories.admissions_repository import admissions_repository

load_dotenv(override=True)
logger = logging.getLogger(__name__)

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")
WHATSAPP_MAX_RETRIES = int(os.getenv("WHATSAPP_MAX_RETRIES", "3"))

WHATSAPP_TEMPLATES = {
    "certificate_delivery_media": (
        "Hello Parent, {student_name}'s Learning DNA certificate is ready.\n"
        "Learning type: {learning_archetype}\n"
        "Please find the certificate attached."
    ),
    "certificate_delivery_link": (
        "Hello Parent, {student_name}'s Learning DNA certificate is ready.\n"
        "Learning type: {learning_archetype}\n"
        "Secure download link: {download_url}"
    ),
    "certificate_delivery_failure": (
        "We generated {student_name}'s Learning DNA certificate, but delivery failed.\n"
        "Please contact support with reference: {reference_id}"
    ),
}

_delivery_status_cache: dict[str, dict[str, Any]] = {}


def render_template_message(template_name: str, context: dict[str, Any]) -> str:
    template = WHATSAPP_TEMPLATES.get(template_name)
    if not template:
        raise ValueError(f"Unknown template: {template_name}")
    return template.format(**context)


def _normalize_numbers(to: str) -> tuple[str, str]:
    normalized_to = to if to.startswith("whatsapp:") else f"whatsapp:{to}"
    from_number = TWILIO_WHATSAPP_NUMBER or ""
    normalized_from = from_number if from_number.startswith("whatsapp:") else f"whatsapp:{from_number}"
    return normalized_to, normalized_from


def _log_delivery_event(payload: dict[str, Any]) -> None:
    payload = {**payload, "logged_at_epoch": int(time.time())}
    try:
        supabase.table("whatsapp_delivery_logs").insert(payload).execute()
    except Exception:
        logger.warning("Could not persist whatsapp_delivery_logs row.")
    try:
        context = payload.get("context", {}) or {}
        admissions_repository.create_delivery_log(
            generated_certificate_id=context.get("generated_certificate_id"),
            learning_profile_id=context.get("learning_profile_id"),
            to_number=payload.get("to_number", ""),
            delivery_mode=context.get("delivery_mode", "text"),
            status=payload.get("status", "queued"),
            message_sid=payload.get("message_sid"),
            template_name=context.get("template_name"),
            attempt_count=int(payload.get("attempt", 1)),
            error_code=payload.get("error_code"),
            error_message=payload.get("error_message"),
            payload=payload,
        )
    except Exception:
        logger.warning("Could not persist delivery_logs row.")


def update_delivery_status(message_sid: str, status: str, error_code: str | None = None, error_message: str | None = None) -> None:
    _delivery_status_cache[message_sid] = {
        "message_sid": message_sid,
        "status": status,
        "error_code": error_code,
        "error_message": error_message,
        "updated_at_epoch": int(time.time()),
    }
    _log_delivery_event(
        {
            "message_sid": message_sid,
            "status": status,
            "error_code": error_code,
            "error_message": error_message,
            "channel": "whatsapp",
            "event_type": "status_callback",
        }
    )


LOCKED_WHATSAPP_TO = "+919398885042"


def _send_with_retry(
    *,
    to: str,
    body: str,
    media_url: list[str] | None = None,
    status_callback_url: str | None = None,
    max_retries: int | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Lock all WhatsApp delivery to the single authorized number only.
    to = LOCKED_WHATSAPP_TO
    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN:
        return {"success": False, "error": "Credentials missing"}

    retries = max_retries if max_retries is not None else WHATSAPP_MAX_RETRIES
    retries = max(1, retries)
    normalized_to, normalized_from = _normalize_numbers(to)
    last_error = None

    for attempt in range(1, retries + 1):
        try:
            client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
            payload = {
                "from_": normalized_from,
                "body": body,
                "to": normalized_to,
            }
            if media_url:
                payload["media_url"] = media_url
            if status_callback_url and not status_callback_url.startswith("http://localhost") and not status_callback_url.startswith("http://127.0.0.1"):
                payload["status_callback"] = status_callback_url

            response = client.messages.create(**payload)
            result = {"success": True, "sid": response.sid, "attempt": attempt}
            _delivery_status_cache[response.sid] = {"message_sid": response.sid, "status": "queued"}
            _log_delivery_event(
                {
                    "message_sid": response.sid,
                    "status": "queued",
                    "attempt": attempt,
                    "to_number": normalized_to,
                    "channel": "whatsapp",
                    "event_type": "send",
                    "context": context or {},
                }
            )
            return result
        except Exception as e:
            last_error = str(e)
            logger.exception("WhatsApp send attempt failed", extra={"attempt": attempt})
            _log_delivery_event(
                {
                    "message_sid": None,
                    "status": "failed_attempt",
                    "attempt": attempt,
                    "to_number": normalized_to,
                    "error_message": last_error,
                    "channel": "whatsapp",
                    "event_type": "send",
                    "context": context or {},
                }
            )
            if attempt < retries:
                time.sleep(0.5 * attempt)

    return {"success": False, "error": last_error or "Unknown delivery error", "attempts": retries}

def publish_pdf(content: bytes) -> str:
    from db import supabase
    from uuid import uuid4
    if not content.startswith(b"%PDF"):
        raise ValueError("Expected PDF content")
    bucket = supabase.storage.from_("school-reports")
    key = f"lumora/{uuid4().hex}.pdf"
    bucket.upload(key,content,file_options={"content-type":"application/pdf","cache-control":"0"})
    signed = bucket.create_signed_url(key,3600)
    return signed["signedURL"]


def _make_public_url(local_url: str) -> str:
    from pathlib import Path
    from urllib.parse import urlsplit,unquote
    parsed = urlsplit(local_url.replace(chr(92),"/"))
    path = unquote(parsed.path).lstrip("/")
    if path.startswith("learning-dna/certificate/download/"):
        from app.services.learning_dna_certificate_service import learning_dna_certificate_service
        path = learning_dna_certificate_service.resolve_private_download(path.split("/")[-1])
    if path.startswith("pdfs/") or str(path).startswith("pdfs"+chr(92)):
        pdf = Path(path).resolve()
        if pdf.is_relative_to(Path("pdfs").resolve()) and pdf.suffix.lower()==".pdf":
            return publish_pdf(pdf.read_bytes())
    if parsed.scheme=="https" and parsed.hostname and "ngrok" not in parsed.hostname:
        return local_url
    raise ValueError("PDF could not be resolved for delivery.")


def send_whatsapp_message(to: str, message: str):
    return _send_with_retry(to=to, body=message, context={"message_type": "text"})


def send_whatsapp_message_template(
    *,
    to: str,
    template_name: str,
    template_context: dict[str, Any],
    status_callback_url: str | None = None,
    max_retries: int | None = None,
    context: dict[str, Any] | None = None,
):
    message = render_template_message(template_name, template_context)
    return _send_with_retry(
        to=to,
        body=message,
        status_callback_url=status_callback_url,
        max_retries=max_retries,
        context={**(context or {}), "message_type": "template", "template_name": template_name},
    )


def send_whatsapp_media(
    to: str,
    file_url: str,
    message: str = "Your Learning DNA Report is ready 📄",
    status_callback_url: str | None = None,
    max_retries: int | None = None,
    context: dict[str, Any] | None = None,
):
    public_file_url = _make_public_url(file_url)
    return _send_with_retry(
        to=to,
        body=message,
        media_url=[public_file_url],
        status_callback_url=status_callback_url,
        max_retries=max_retries,
        context={**(context or {}), "message_type": "media"},
    )


def send_certificate_delivery(
    *,
    to: str,
    student_name: str,
    learning_archetype: str,
    delivery_mode: str,
    file_url: str,
    status_callback_url: str | None = None,
    max_retries: int | None = None,
    generated_certificate_id: int | None = None,
    learning_profile_id: int | None = None,
) -> dict[str, Any]:
    event_context = {
        "generated_certificate_id": generated_certificate_id,
        "learning_profile_id": learning_profile_id,
        "delivery_mode": delivery_mode,
    }
    if delivery_mode == "media":
        message = render_template_message(
            "certificate_delivery_media",
            {"student_name": student_name, "learning_archetype": learning_archetype},
        )

        public_file_url = _make_public_url(file_url)

        # Twilio silently drops media messages if it cannot fetch the file URL
        # (dead tunnel, localhost, 404...). Fall back to a text message carrying
        # the download link so the user ALWAYS receives something.
        result = send_whatsapp_media(
            to=to,
            file_url=public_file_url,
            message=message,
            status_callback_url=status_callback_url,
            max_retries=max_retries,
            context=event_context,
        )
        if result.get("success"):
            return result

        logger.warning("Media delivery failed (%s); falling back to secure_link text.", result.get("error"))
        link_message = render_template_message(
            "certificate_delivery_link",
            {
                "student_name": student_name,
                "learning_archetype": learning_archetype,
                "download_url": public_file_url,
            },
        )
        fallback = _send_with_retry(
            to=to,
            body=link_message,
            status_callback_url=status_callback_url,
            max_retries=max_retries,
            context={**event_context, "message_type": "template", "template_name": "certificate_delivery_link", "media_fallback": True},
        )
        fallback["media_attempt"] = result
        return fallback

    if delivery_mode == "secure_link":
        return send_whatsapp_message_template(
            to=to,
            template_name="certificate_delivery_link",
            template_context={
                "student_name": student_name,
                "learning_archetype": learning_archetype,
                "download_url": _make_public_url(file_url),
            },
            status_callback_url=status_callback_url,
            max_retries=max_retries,
            context=event_context,
        )

    raise ValueError("delivery_mode must be 'media' or 'secure_link'.")
