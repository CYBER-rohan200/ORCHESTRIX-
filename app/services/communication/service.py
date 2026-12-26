"""
3-Way Communication Hub Service
Teacher-Parent-Student messaging with AI summaries, translations, voice notes
"""

import json
import logging
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from db import supabase
from app.core.websockets.manager import manager, EventType
from app.agents.ai_agent import generate_ai_response

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/communication")
DATA_DIR.mkdir(parents=True, exist_ok=True)


class MessageType(str, Enum):
    TEXT = "text"
    VOICE = "voice"
    IMAGE = "image"
    FILE = "file"
    SYSTEM = "system"
    AI_SUMMARY = "ai_summary"


class ParticipantRole(str, Enum):
    TEACHER = "teacher"
    PARENT = "parent"
    STUDENT = "student"
    ADMIN = "admin"


class ThreadType(str, Enum):
    GENERAL = "general"
    ACADEMIC = "academic"
    BEHAVIORAL = "behavioral"
    ATTENDANCE = "attendance"
    ADMISSIONS = "admissions"
    CERTIFICATE = "certificate"


@dataclass
class ThreadParticipant:
    user_id: int
    role: ParticipantRole
    student_id: Optional[int] = None
    joined_at: datetime = field(default_factory=datetime.utcnow)
    last_read_at: Optional[datetime] = None
    muted: bool = False


@dataclass
class Message:
    id: str
    thread_id: str
    sender_id: int
    sender_role: ParticipantRole
    content: str
    message_type: MessageType
    media_url: Optional[str] = None
    translations: Dict[str, str] = field(default_factory=dict)
    reply_to: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    read_by: List[int] = field(default_factory=list)
    deleted: bool = False


@dataclass
class ConversationThread:
    id: str
    title: str
    thread_type: ThreadType
    student_id: int
    participants: List[ThreadParticipant] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    last_message_at: Optional[datetime] = None
    last_message_preview: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    archived: bool = False


@dataclass
class AISummary:
    thread_id: str
    period_start: datetime
    period_end: datetime
    summary: str
    key_points: List[str]
    action_items: List[str]
    sentiment: str
    participants_involved: List[int]
    generated_at: datetime = field(default_factory=datetime.utcnow)


class CommunicationService:
    def __init__(self):
        self._threads: Dict[str, ConversationThread] = {}
        self._messages: Dict[str, List[Message]] = {}
        self._load_threads()

    def _load_threads(self):
        try:
            response = supabase.table("communication_threads").select("*").eq("archived", False).execute()
            for row in (response.data or []):
                thread = ConversationThread(
                    id=row["id"],
                    title=row["title"],
                    thread_type=ThreadType(row["thread_type"]),
                    student_id=row["student_id"],
                    participants=[ThreadParticipant(**p) for p in row.get("participants", [])],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                    last_message_at=datetime.fromisoformat(row["last_message_at"]) if row.get("last_message_at") else None,
                    last_message_preview=row.get("last_message_preview", ""),
                    metadata=row.get("metadata", {}),
                    archived=row.get("archived", False)
                )
                self._threads[row["id"]] = thread

                msg_response = supabase.table("communication_messages").select("*").eq("thread_id", row["id"]).order("created_at").execute()
                self._messages[row["id"]] = [Message(**m) for m in (msg_response.data or [])]

            logger.info(f"Loaded {len(self._threads)} communication threads")
        except Exception as e:
            logger.warning(f"Could not load communication threads: {e}")

    def _save_thread(self, thread: ConversationThread):
        try:
            payload = {
                "id": thread.id, "title": thread.title,
                "thread_type": thread.thread_type.value,
                "student_id": thread.student_id,
                "participants": [asdict(p) for p in thread.participants],
                "created_at": thread.created_at.isoformat(),
                "updated_at": thread.updated_at.isoformat(),
                "last_message_at": thread.last_message_at.isoformat() if thread.last_message_at else None,
                "last_message_preview": thread.last_message_preview,
                "metadata": thread.metadata, "archived": thread.archived
            }
            supabase.table("communication_threads").upsert(payload).execute()
        except Exception as e:
            logger.error(f"Failed to save thread: {e}")

    def _save_message(self, message: Message):
        try:
            payload = {
                "id": message.id, "thread_id": message.thread_id,
                "sender_id": message.sender_id, "sender_role": message.sender_role.value,
                "content": message.content, "message_type": message.message_type.value,
                "media_url": message.media_url, "translations": message.translations,
                "reply_to": message.reply_to, "metadata": message.metadata,
                "created_at": message.created_at.isoformat(),
                "read_by": message.read_by, "deleted": message.deleted
            }
            supabase.table("communication_messages").upsert(payload).execute()
        except Exception as e:
            logger.error(f"Failed to save message: {e}")

    def create_thread(
        self, title: str, thread_type: ThreadType, student_id: int,
        participants: List[ThreadParticipant], metadata: Optional[Dict] = None
    ) -> ConversationThread:
        thread_id = str(uuid.uuid4())
        thread = ConversationThread(
            id=thread_id, title=title, thread_type=thread_type,
            student_id=student_id, participants=participants, metadata=metadata or {}
        )
        self._threads[thread_id] = thread
        self._messages[thread_id] = []
        self._save_thread(thread)
        self._notify_participants(thread, EventType.NEW_MESSAGE, {"type": "thread_created", "thread": self._thread_to_dict(thread)})
        return thread

    def get_thread(self, thread_id: str) -> Optional[ConversationThread]:
        return self._threads.get(thread_id)

    def get_threads_for_student(self, student_id: int, role: Optional[ParticipantRole] = None) -> List[ConversationThread]:
        threads = [t for t in self._threads.values() if t.student_id == student_id and not t.archived]
        if role:
            threads = [t for t in threads if any(p.role == role for p in t.participants)]
        return sorted(threads, key=lambda t: t.last_message_at or t.created_at, reverse=True)

    def get_threads_for_user(self, user_id: int, role: ParticipantRole) -> List[ConversationThread]:
        threads = []
        for thread in self._threads.values():
            if thread.archived: continue
            for p in thread.participants:
                if p.user_id == user_id and p.role == role:
                    threads.append(thread); break
        return sorted(threads, key=lambda t: t.last_message_at or t.created_at, reverse=True)

    def add_message(
        self, thread_id: str, sender_id: int, sender_role: ParticipantRole,
        content: str, message_type: MessageType = MessageType.TEXT,
        media_url: Optional[str] = None, reply_to: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> Optional[Message]:
        thread = self._threads.get(thread_id)
        if not thread: return None

        if not any(p.user_id == sender_id and p.role == sender_role for p in thread.participants):
            logger.warning(f"User {sender_id} not authorized for thread {thread_id}")
            return None

        message = Message(
            id=str(uuid.uuid4()), thread_id=thread_id, sender_id=sender_id,
            sender_role=sender_role, content=content, message_type=message_type,
            media_url=media_url, reply_to=reply_to, metadata=metadata or {}
        )
        message.translations = self._translate_message(content)

        if thread_id not in self._messages: self._messages[thread_id] = []
        self._messages[thread_id].append(message)
        self._save_message(message)

        thread.last_message_at = datetime.utcnow()
        thread.last_message_preview = content[:100] + ("..." if len(content) > 100 else "")
        thread.updated_at = datetime.utcnow()
        self._save_thread(thread)

        self._broadcast_message(thread, message)
        return message

    def _broadcast_message(self, thread: ConversationThread, message: Message):
        import asyncio
        asyncio.create_task(manager.broadcast_to_student_rooms(
            student_ids=[thread.student_id], event=EventType.NEW_MESSAGE,
            data={"thread_id": thread.id, "thread_title": thread.title,
                  "message": self._message_to_dict(message), "sender_role": message.sender_role.value}
        ))

    def _translate_message(self, text: str, target_langs: List[str] = None) -> Dict[str, str]:
        target_langs = target_langs or ["hi", "es", "fr", "ta", "te"]
        return {lang: f"[{lang}] {text}" for lang in target_langs}

    def mark_as_read(self, thread_id: str, user_id: int) -> bool:
        thread = self._threads.get(thread_id)
        if not thread: return False

        for p in thread.participants:
            if p.user_id == user_id:
                p.last_read_at = datetime.utcnow(); break

        messages = self._messages.get(thread_id, [])
        for m in messages:
            if user_id not in m.read_by:
                m.read_by.append(user_id)
                self._save_message(m)

        self._save_thread(thread)
        return True

    def get_unread_count(self, thread_id: str, user_id: int) -> int:
        messages = self._messages.get(thread_id, [])
        thread = self._threads.get(thread_id)
        if not thread: return 0

        p = next((p for p in thread.participants if p.user_id == user_id), None)
        if not p or not p.last_read_at: return len(messages)

        return sum(1 for m in messages if m.created_at > p.last_read_at and m.sender_id != user_id)

    def generate_ai_summary(self, thread_id: str, period_days: int = 7) -> Optional[AISummary]:
        thread = self._threads.get(thread_id)
        if not thread: return None

        messages = self._messages.get(thread_id, [])
        if not messages: return None

        cutoff = datetime.utcnow() - timedelta(days=period_days)
        recent = [m for m in messages if m.created_at >= cutoff and not m.deleted]
        if not recent: return None

        conversation = "\n".join([f"[{m.sender_role.value}] {m.content}" for m in recent])

        prompt = f"""
        Summarize this conversation between teacher, parent, and student about a student's progress.

        CONVERSATION:
        {conversation}

        Provide JSON:
        {{"summary": "2-3 sentence overview", "key_points": ["p1", "p2"], "action_items": ["a1", "a2"], "sentiment": "positive|neutral|negative"}}
        """

        try:
            response = generate_ai_response(prompt)
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            parsed = json.loads(json_match.group(0)) if json_match else {
                "summary": response[:200], "key_points": [], "action_items": [], "sentiment": "neutral"
            }

            summary = AISummary(
                thread_id=thread_id, period_start=cutoff, period_end=datetime.utcnow(),
                summary=parsed.get("summary", ""), key_points=parsed.get("key_points", []),
                action_items=parsed.get("action_items", []), sentiment=parsed.get("sentiment", "neutral"),
                participants_involved=list(set(m.sender_id for m in recent))
            )

            self.add_message(
                thread_id=thread_id, sender_id=0, sender_role=ParticipantRole.ADMIN,
                content=f"📋 **AI Summary ({period_days} days)**: {summary.summary}",
                message_type=MessageType.AI_SUMMARY, metadata={"ai_summary": asdict(summary)}
            )

            import asyncio
            asyncio.create_task(manager.broadcast_to_student_rooms(
                student_ids=[thread.student_id], event=EventType.AI_SUMMARY_READY, data=asdict(summary)
            ))

            return summary
        except Exception as e:
            logger.error(f"Failed to generate AI summary: {e}")
            return None

    def add_participant(self, thread_id: str, participant: ThreadParticipant) -> bool:
        thread = self._threads.get(thread_id)
        if not thread: return False
        if any(p.user_id == participant.user_id for p in thread.participants): return False

        thread.participants.append(participant)
        thread.updated_at = datetime.utcnow()
        self._save_thread(thread)

        self._notify_participants(thread, EventType.NEW_MESSAGE, {"type": "participant_added", "thread_id": thread_id, "participant": asdict(participant)})
        return True

    def remove_participant(self, thread_id: str, user_id: int) -> bool:
        thread = self._threads.get(thread_id)
        if not thread: return False
        thread.participants = [p for p in thread.participants if p.user_id != user_id]
        thread.updated_at = datetime.utcnow()
        self._save_thread(thread)
        return True

    def archive_thread(self, thread_id: str) -> bool:
        thread = self._threads.get(thread_id)
        if not thread: return False
        thread.archived = True; thread.updated_at = datetime.utcnow()
        self._save_thread(thread)
        return True

    def _thread_to_dict(self, thread: ConversationThread) -> Dict:
        return {"id": thread.id, "title": thread.title, "thread_type": thread.thread_type.value,
                "student_id": thread.student_id, "participants": [asdict(p) for p in thread.participants],
                "created_at": thread.created_at.isoformat(), "updated_at": thread.updated_at.isoformat(),
                "last_message_at": thread.last_message_at.isoformat() if thread.last_message_at else None,
                "last_message_preview": thread.last_message_preview, "unread_count": 0}

    def _message_to_dict(self, message: Message) -> Dict:
        return {"id": message.id, "thread_id": message.thread_id, "sender_id": message.sender_id,
                "sender_role": message.sender_role.value, "content": message.content,
                "message_type": message.message_type.value, "media_url": message.media_url,
                "translations": message.translations, "reply_to": message.reply_to,
                "created_at": message.created_at.isoformat(), "read_by": message.read_by}

    def _notify_participants(self, thread: ConversationThread, event: EventType, data: Dict):
        import asyncio
        asyncio.create_task(manager.broadcast_to_student_rooms(student_ids=[thread.student_id], event=event, data=data))

    def get_messages(self, thread_id: str, limit: int = 50, before: Optional[datetime] = None) -> List[Message]:
        messages = self._messages.get(thread_id, [])
        if before: messages = [m for m in messages if m.created_at < before]
        return sorted(messages, key=lambda m: m.created_at, reverse=True)[:limit]

    def search_messages(self, student_id: int, query: str, limit: int = 20) -> List[Dict]:
        threads = self.get_threads_for_student(student_id)
        results = []
        for thread in threads:
            for msg in self._messages.get(thread.id, []):
                if query.lower() in msg.content.lower() and not msg.deleted:
                    results.append({"thread_id": thread.id, "thread_title": thread.title, "message": self._message_to_dict(msg)})
                    if len(results) >= limit: return results
        return results


communication_service = CommunicationService()
