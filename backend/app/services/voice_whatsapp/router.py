"""
Voice WhatsApp API Routes
Endpoints for voice message processing and TTS generation
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from pydantic import BaseModel

from app.services.voice_whatsapp.service import voice_whatsapp_service, VoiceProvider, TTSProvider
from app.api.students import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice-whatsapp", tags=["voice-whatsapp"])


class ProcessVoiceRequest(BaseModel):
    media_url: str
    from_number: str
    message_sid: str


class TTSRequest(BaseModel):
    text: str
    voice: str = "default"


@router.post("/process", dependencies=[Depends(require_admin)])
async def process_voice_message(request: ProcessVoiceRequest):
    """Process incoming voice message from WhatsApp webhook"""
    try:
        result = await voice_whatsapp_service.process_voice_message(
            media_url=request.media_url,
            from_number=request.from_number,
            message_sid=request.message_sid
        )
        return result
    except Exception as e:
        logger.exception("Error processing voice message")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/transcribe", dependencies=[Depends(require_admin)])
async def transcribe_audio(file: UploadFile = File(...)):
    """Transcribe an uploaded audio file"""
    try:
        result = await voice_whatsapp_service.transcribe_uploaded_file(file)
        return result
    except Exception as e:
        logger.exception("Error transcribing audio")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/tts", dependencies=[Depends(require_admin)])
async def generate_tts(request: TTSRequest):
    """Generate text-to-speech audio"""
    try:
        result = await voice_whatsapp_service.generate_tts(request.text, request.voice)
        return result
    except Exception as e:
        logger.exception("Error generating TTS")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stt-providers")
async def get_stt_providers():
    return {"providers": [{"value": p.value, "label": p.value.replace("_", " ").title()} for p in VoiceProvider]}


@router.get("/tts-providers")
async def get_tts_providers():
    return {"providers": [{"value": p.value, "label": p.value.replace("_", " ").title()} for p in TTSProvider]}


@router.get("/health")
async def voice_health():
    return {
        "stt_provider": voice_whatsapp_service.stt_provider.value,
        "tts_provider": voice_whatsapp_service.tts_provider.value,
        "whisper_loaded": False,
        "stt_configured": bool(os.getenv("GROQ_API_KEY", "").strip()),
    }
