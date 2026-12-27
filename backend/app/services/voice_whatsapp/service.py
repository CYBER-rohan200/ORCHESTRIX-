"""
Voice WhatsApp Bot Service
Handles voice messages via Whisper STT and TTS for voice replies
"""

import logging
from asyncio import to_thread
import os
import re
import tempfile
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import requests
import httpx
from fastapi import UploadFile

from db import supabase
from app.core.websockets.manager import manager, EventType
from app.agents.ai_agent import generate_ai_response
from whatsapp_service import send_whatsapp_media, send_whatsapp_message

logger = logging.getLogger(__name__)
MAX_AUDIO_BYTES = 24_000_000
GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"

DATA_DIR = Path("data/voice_whatsapp")
DATA_DIR.mkdir(parents=True, exist_ok=True)

AUDIO_DIR = DATA_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class VoiceProvider(str, Enum):
    GROQ = "groq"


class TTSProvider(str, Enum):
    GTTS = "gtts"
    EDGE_TTS = "edge_tts"
    ELEVENLABS = "elevenlabs"


@dataclass
class VoiceMessage:
    id: str
    from_number: str
    user_id: int
    audio_url: str
    duration_seconds: float
    transcription: str
    language: str
    processed: bool = False
    response_text: str = ""
    response_audio_url: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)


class VoiceWhatsAppService:
    def __init__(self):
        self.stt_provider = VoiceProvider.GROQ
        self.tts_provider = TTSProvider.GTTS

        if os.getenv("ELEVENLABS_API_KEY"):
            self.tts_provider = TTSProvider.ELEVENLABS
            logger.info("Will use ElevenLabs TTS")

    async def process_voice_message(
        self, media_url: str, from_number: str, message_sid: str
    ) -> Dict[str, Any]:
        try:
            user_id = await self._get_user_id_from_phone(from_number)
            if not user_id:
                return {"success": False, "error": "User not found for phone number"}

            with tempfile.TemporaryDirectory() as directory:
                audio_path = await self._download_twilio_media(media_url, Path(directory))
                if not audio_path:
                    return {"success": False, "error": "Failed to download audio"}
                transcription = await self._transcribe_audio(audio_path)
                duration = await self._get_audio_duration(audio_path)
            if not transcription:
                return {"success": False, "error": "Failed to transcribe audio"}

            logger.info("Transcribed WhatsApp voice message")

            voice_msg = VoiceMessage(
                id=str(uuid.uuid4()),
                from_number=from_number,
                user_id=user_id,
                audio_url=media_url,
                duration_seconds=duration,
                transcription=transcription,
                language="en"
            )

            from app.graph import graph
            result = await to_thread(graph.invoke, {"user_id": user_id, "message": transcription})
            response_text = result.get("response", "I'm sorry, I couldn't process that.")

            response_audio_path = await self._generate_voice_response(response_text, voice_msg.id)
            response_audio_url = ""

            if response_audio_path:
                response_audio_url = await self._upload_audio(response_audio_path)
                voice_msg.response_audio_url = response_audio_url

            voice_msg.response_text = response_text
            voice_msg.processed = True

            await self._save_voice_message(voice_msg)

            if response_audio_url:
                await to_thread(send_whatsapp_media, to=from_number, file_url=response_audio_url, message=response_text[:100])
            else:
                await to_thread(send_whatsapp_message, to=from_number, message=response_text)

            await manager.broadcast_to_student_rooms(
                student_ids=[user_id],
                event=EventType.NEW_MESSAGE,
                data={"type": "voice_response", "from_number": from_number,
                      "transcription": transcription, "response_text": response_text,
                      "response_audio_url": response_audio_url}
            )

            return {"success": True, "transcription": transcription,
                    "response_text": response_text, "response_audio_url": response_audio_url}

        except Exception as e:
            logger.exception(f"Error processing voice message: {e}")
            return {"success": False, "error": str(e)}

    async def _get_user_id_from_phone(self, phone: str) -> Optional[int]:
        try:
            normalized = phone.replace("whatsapp:", "").replace("+", "")
            response = supabase.table("users").select("id, phone").eq("phone", f"+{normalized}").execute()
            if response.data:
                return response.data[0]["id"]

            link_response = supabase.table("parent_student_link").select("parent_id").eq("parent_id", normalized).execute()
            if link_response.data:
                parent_id = link_response.data[0]["parent_id"]
                user_response = supabase.table("users").select("id").eq("id", parent_id).execute()
                if user_response.data:
                    return user_response.data[0]["id"]

            all_users = supabase.table("users").select("id, phone").execute()
            for user in (all_users.data or []):
                if user.get("phone") and normalized in user["phone"].replace("+", ""):
                    return user["id"]
        except Exception as e:
            logger.error(f"Error looking up user by phone: {e}")
        return None

    async def _download_twilio_media(self, media_url: str, directory: Path) -> Optional[str]:
        account = os.getenv("TWILIO_ACCOUNT_SID", "")
        token = os.getenv("TWILIO_AUTH_TOKEN", "")
        url = urlsplit(media_url)
        resource = rf"/2010-04-01/Accounts/{re.escape(account)}/Messages/(?:SM|MM)[a-fA-F0-9]{{32}}/Media/ME[a-fA-F0-9]{{32}}"
        if not account or not token or url.scheme != "https" or url.netloc != "api.twilio.com" or not re.fullmatch(resource, url.path):
            return None
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                async with client.stream("GET", media_url, auth=(account, token)) as response:
                    response.raise_for_status()
                    media_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                    ext = {
                        "audio/ogg": ".ogg", "audio/opus": ".ogg", "audio/mpeg": ".mp3",
                        "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mp4": ".m4a",
                        "audio/aac": ".m4a", "audio/webm": ".webm", "audio/flac": ".flac",
                    }.get(media_type)
                    if not ext:
                        return None
                    file_path = directory / f"voice{ext}"
                    size = 0
                    with file_path.open("wb") as destination:
                        async for chunk in response.aiter_bytes(64 * 1024):
                            size += len(chunk)
                            if size > MAX_AUDIO_BYTES:
                                return None
                            destination.write(chunk)
                    return str(file_path) if size else None
        except (httpx.HTTPError, OSError) as exc:
            logger.warning("Twilio audio download failed: %s", type(exc).__name__)
            return None

    async def transcribe_twilio_media(self, media_url: str) -> Optional[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = await self._download_twilio_media(media_url, Path(directory))
            return await self._transcribe_audio(path) if path else None

    async def _transcribe_audio(self, audio_path: str) -> Optional[str]:
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key:
            logger.warning("GROQ_API_KEY is missing; transcription is unavailable")
            return None
        try:
            path = Path(audio_path)
            if not 0 < path.stat().st_size <= MAX_AUDIO_BYTES:
                return None
            async with httpx.AsyncClient(timeout=45) as client:
                with path.open("rb") as audio:
                    response = await client.post(
                        GROQ_TRANSCRIPTION_URL,
                        headers={"Authorization": f"Bearer {api_key}"},
                        files={"file": (path.name, audio)},
                        data={
                            "model": os.getenv("GROQ_TRANSCRIPTION_MODEL", "whisper-large-v3-turbo"),
                            "response_format": "json",
                        },
                    )
            response.raise_for_status()
            return response.json()["text"].strip() or None
        except (httpx.HTTPError, OSError, ValueError, KeyError, AttributeError) as exc:
            logger.warning("Groq transcription failed: %s", type(exc).__name__)
        return None

    async def _generate_voice_response(self, text: str, message_id: str) -> Optional[str]:
        try:
            if self.tts_provider == TTSProvider.GTTS:
                return await self._generate_gtts(text, message_id)
            elif self.tts_provider == TTSProvider.EDGE_TTS:
                return await self._generate_edge_tts(text, message_id)
            elif self.tts_provider == TTSProvider.ELEVENLABS:
                return await self._generate_elevenlabs(text, message_id)
        except Exception as e:
            logger.error(f"TTS generation failed: {e}")
        return None

    async def _generate_gtts(self, text: str, message_id: str) -> Optional[str]:
        try:
            from gtts import gTTS
            tts = gTTS(text=text, lang='en', slow=False)
            file_path = AUDIO_DIR / f"response_{message_id}.mp3"
            tts.save(str(file_path))
            return str(file_path)
        except Exception as e:
            logger.error(f"gTTS failed: {e}")
        return None

    async def _generate_edge_tts(self, text: str, message_id: str) -> Optional[str]:
        try:
            import edge_tts
            communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
            file_path = AUDIO_DIR / f"response_{message_id}.mp3"
            await communicate.save(str(file_path))
            return str(file_path)
        except Exception as e:
            logger.error(f"Edge TTS failed: {e}")
        return None

    async def _generate_elevenlabs(self, text: str, message_id: str) -> Optional[str]:
        try:
            api_key = os.getenv("ELEVENLABS_API_KEY")
            voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {"Accept": "audio/mpeg", "Content-Type": "application/json", "xi-api-key": api_key}
            data = {"text": text, "model_id": "eleven_monolingual_v1", "voice_settings": {"stability": 0.5, "similarity_boost": 0.5}}
            response = await to_thread(requests.post, url, json=data, headers=headers, timeout=30)
            response.raise_for_status()
            file_path = AUDIO_DIR / f"response_{message_id}.mp3"
            file_path.write_bytes(response.content)
            return str(file_path)
        except Exception as e:
            logger.error(f"ElevenLabs TTS failed: {e}")
        return None

    async def _upload_audio(self, file_path: str) -> str:
        filename = Path(file_path).name
        base_url = os.getenv("PUBLIC_BASE_URL", "https://your-ngrok-url.ngrok.io")
        return f"{base_url}/audio/{filename}"

    async def _get_audio_duration(self, file_path: str) -> float:
        try:
            import mutagen
            audio = mutagen.File(file_path)
            if audio and audio.info:
                return float(audio.info.length)
        except Exception:
            pass
        return 0.0

    async def _save_voice_message(self, voice_msg: VoiceMessage):
        try:
            payload = {"id": voice_msg.id, "from_number": voice_msg.from_number, "user_id": voice_msg.user_id,
                       "audio_url": voice_msg.audio_url, "duration_seconds": voice_msg.duration_seconds,
                       "transcription": voice_msg.transcription, "language": voice_msg.language,
                       "processed": voice_msg.processed, "response_text": voice_msg.response_text,
                       "response_audio_url": voice_msg.response_audio_url,
                       "created_at": voice_msg.created_at.isoformat()}
            supabase.table("voice_messages").upsert(payload).execute()
        except Exception as e:
            logger.error(f"Failed to save voice message: {e}")

    async def transcribe_uploaded_file(self, file: UploadFile) -> Dict[str, Any]:
        ext = Path(file.filename or "").suffix.lower()
        if ext not in {".wav", ".ogg", ".mp3", ".webm", ".flac", ".mp4", ".mpeg", ".mpga", ".m4a"}:
            return {"success": False, "error": "Unsupported audio format"}
        try:
            with tempfile.TemporaryDirectory() as directory:
                file_path = Path(directory) / f"upload{ext}"
                size = 0
                with file_path.open("wb") as destination:
                    while chunk := await file.read(64 * 1024):
                        size += len(chunk)
                        if size > MAX_AUDIO_BYTES:
                            return {"success": False, "error": "Audio exceeds 24 MB"}
                        destination.write(chunk)
                transcription = await self._transcribe_audio(str(file_path))
                if not transcription:
                    return {"success": False, "error": "Audio could not be transcribed"}
                return {"success": True, "transcription": transcription, "duration": await self._get_audio_duration(str(file_path))}
        except Exception as e:
            logger.error(f"Upload transcription failed: {e}")
            return {"success": False, "error": str(e)}

    async def generate_tts(self, text: str, voice: str = "default") -> Dict[str, Any]:
        try:
            message_id = str(uuid.uuid4())
            audio_path = await self._generate_voice_response(text, message_id)
            if audio_path:
                audio_url = await self._upload_audio(audio_path)
                return {"success": True, "audio_url": audio_url}
            return {"success": False, "error": "TTS generation failed"}
        except Exception as e:
            logger.error(f"TTS API failed: {e}")
            return {"success": False, "error": str(e)}


voice_whatsapp_service = VoiceWhatsAppService()
