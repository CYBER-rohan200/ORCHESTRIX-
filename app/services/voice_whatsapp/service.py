"""
Voice WhatsApp Bot Service
Handles voice messages via Whisper STT and TTS for voice replies
"""

import asyncio
import logging
import os
import tempfile
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from fastapi import UploadFile

from db import supabase
from app.core.websockets.manager import manager, EventType
from app.agents.ai_agent import generate_ai_response
from whatsapp_service import send_whatsapp_media, send_whatsapp_message

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/voice_whatsapp")
DATA_DIR.mkdir(parents=True, exist_ok=True)

AUDIO_DIR = DATA_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class VoiceProvider(str, Enum):
    WHISPER_LOCAL = "whisper_local"
    WHISPER_API = "whisper_api"
    GOOGLE_STT = "google_stt"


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
        self.stt_provider = VoiceProvider.WHISPER_LOCAL
        self.tts_provider = TTSProvider.GTTS
        self.whisper_model = None
        self._init_models()

    def _init_models(self):
        try:
            import whisper
            self.whisper_model = whisper.load_model("base")
            self.stt_provider = VoiceProvider.WHISPER_LOCAL
            logger.info("Loaded local Whisper model")
        except Exception as e:
            logger.warning(f"Could not load local Whisper: {e}")
            if os.getenv("OPENAI_API_KEY"):
                self.stt_provider = VoiceProvider.WHISPER_API
                logger.info("Will use Whisper API")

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

            audio_path = await self._download_twilio_media(media_url, message_sid)
            if not audio_path:
                return {"success": False, "error": "Failed to download audio"}

            transcription = await self._transcribe_audio(audio_path)
            if not transcription:
                return {"success": False, "error": "Failed to transcribe audio"}

            logger.info(f"Transcribed voice from {from_number}: {transcription[:100]}")

            voice_msg = VoiceMessage(
                id=str(uuid.uuid4()),
                from_number=from_number,
                user_id=user_id,
                audio_url=media_url,
                duration_seconds=await self._get_audio_duration(audio_path),
                transcription=transcription,
                language="en"
            )

            from main import graph
            result = graph.invoke({"user_id": user_id, "message": transcription})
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
                await send_whatsapp_media(to=from_number, file_url=response_audio_url, message=response_text[:100])
            else:
                await send_whatsapp_message(to=from_number, message=response_text)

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

    async def _download_twilio_media(self, media_url: str, message_sid: str) -> Optional[str]:
        try:
            auth = (os.getenv("TWILIO_ACCOUNT_SID"), os.getenv("TWILIO_AUTH_TOKEN"))
            response = requests.get(media_url, auth=auth, timeout=30)
            response.raise_for_status()

            ext = ".ogg"
            if "audio/mpeg" in response.headers.get("Content-Type", ""):
                ext = ".mp3"
            elif "audio/wav" in response.headers.get("Content-Type", ""):
                ext = ".wav"

            file_path = AUDIO_DIR / f"{message_sid}{ext}"
            file_path.write_bytes(response.content)
            return str(file_path)
        except Exception as e:
            logger.error(f"Failed to download Twilio media: {e}")
            return None

    async def _transcribe_audio(self, audio_path: str) -> Optional[str]:
        try:
            if self.stt_provider == VoiceProvider.WHISPER_LOCAL and self.whisper_model:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, self.whisper_model.transcribe, audio_path)
                return result.get("text", "").strip()
            elif self.stt_provider == VoiceProvider.WHISPER_API:
                return await self._transcribe_whisper_api(audio_path)
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
        return None

    async def _transcribe_whisper_api(self, audio_path: str) -> Optional[str]:
        try:
            import openai
            client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            with open(audio_path, "rb") as f:
                transcript = client.audio.transcriptions.create(model="whisper-1", file=f, response_format="text")
            return transcript.strip()
        except Exception as e:
            logger.error(f"Whisper API failed: {e}")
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
            response = requests.post(url, json=data, headers=headers)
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
        try:
            ext = Path(file.filename).suffix or ".wav"
            file_path = AUDIO_DIR / f"upload_{uuid.uuid4()}{ext}"
            content = await file.read()
            file_path.write_bytes(content)
            transcription = await self._transcribe_audio(str(file_path))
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
