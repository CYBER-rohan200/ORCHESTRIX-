"""
WebSocket Connection Manager for Real-time Updates
Supports multi-user rooms, typing indicators, presence, and event broadcasting
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """Types of real-time events"""
    # Connection events
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    PRESENCE_UPDATE = "presence_update"

    # Student events
    STUDENT_UPDATED = "student_updated"
    ATTENDANCE_UPDATED = "attendance_updated"
    MARKS_UPDATED = "marks_updated"
    RISK_ALERT = "risk_alert"

    # Kiosk workflow events
    KIOSK_SESSION_STARTED = "kiosk_session_started"
    KIOSK_QUESTION_CHANGED = "kiosk_question_changed"
    KIOSK_PROFILE_GENERATED = "kiosk_profile_generated"
    KIOSK_CERTIFICATE_READY = "kiosk_certificate_ready"
    KIOSK_DELIVERY_SENT = "kiosk_delivery_sent"
    KIOSK_WORKFLOW_COMPLETE = "kiosk_workflow_complete"
    KIOSK_ERROR = "kiosk_error"

    # Communication events
    NEW_MESSAGE = "new_message"
    MESSAGE_READ = "message_read"
    TYPING_START = "typing_start"
    TYPING_STOP = "typing_stop"
    AI_SUMMARY_READY = "ai_summary_ready"

    # Predictive analytics
    RISK_SCORE_UPDATED = "risk_score_updated"
    INTERVENTION_SUGGESTED = "intervention_suggested"

    # Gamification
    ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
    XP_GAINED = "xp_gained"
    ARCHETYPE_EVOLVED = "archetype_evolved"

    # System
    NOTIFICATION = "notification"
    ERROR = "error"


@dataclass
class Connection:
    """Represents a WebSocket connection with metadata"""
    websocket: WebSocket
    user_id: int
    role: str  # "parent", "teacher", "student", "admin"
    student_ids: Set[int] = field(default_factory=set)
    session_ids: Set[str] = field(default_factory=set)
    connected_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ConnectionManager:
    """
    Manages WebSocket connections with room-based broadcasting.
    Supports:
    - User-specific connections
    - Student-specific rooms (parents/teachers watching a student)
    - Session-specific rooms (kiosk workflow tracking)
    - Role-based broadcasting
    - Typing indicators
    - Presence tracking
    """

    def __init__(self):
        self.connections: Dict[str, Connection] = {}
        self.user_connections: Dict[int, Set[str]] = defaultdict(set)
        self.student_rooms: Dict[int, Set[str]] = defaultdict(set)
        self.session_rooms: Dict[str, Set[str]] = defaultdict(set)
        self.role_rooms: Dict[str, Set[str]] = defaultdict(set)
        self.typing_users: Dict[str, Dict[int, datetime]] = defaultdict(dict)
        self._cleanup_task: Optional[asyncio.Task] = None

    def _ensure_cleanup_task(self):
        """Start the cleanup task lazily when there's a running event loop"""
        if self._cleanup_task is None:
            try:
                loop = asyncio.get_running_loop()
                async def cleanup():
                    while True:
                        await asyncio.sleep(30)
                        await self._cleanup_stale()
                self._cleanup_task = loop.create_task(cleanup())
            except RuntimeError:
                # No running loop yet, task will be created on first connection
                pass

    async def _cleanup_stale(self):
        now = datetime.utcnow()
        for room_key, users in self.typing_users.items():
            stale_users = [
                uid for uid, ts in users.items()
                if (now - ts).total_seconds() > 5
            ]
            for uid in stale_users:
                del users[uid]

    def _generate_connection_id(self) -> str:
        import uuid
        return str(uuid.uuid4())

    async def connect(
        self,
        websocket: WebSocket,
        user_id: int,
        role: str,
        student_ids: Optional[List[int]] = None,
        session_ids: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        self._ensure_cleanup_task()
        await websocket.accept()

        conn_id = self._generate_connection_id()
        connection = Connection(
            websocket=websocket,
            user_id=user_id,
            role=role,
            student_ids=set(student_ids or []),
            session_ids=set(session_ids or []),
            metadata=metadata or {}
        )

        self.connections[conn_id] = connection
        self.user_connections[user_id].add(conn_id)
        self.role_rooms[role].add(conn_id)

        for sid in connection.student_ids:
            self.student_rooms[sid].add(conn_id)

        for sid in connection.session_ids:
            self.session_rooms[sid].add(conn_id)

        await self.broadcast_to_student_rooms(
            student_ids=list(connection.student_ids),
            event=EventType.PRESENCE_UPDATE,
            data={
                "user_id": user_id,
                "role": role,
                "status": "online",
                "timestamp": datetime.utcnow().isoformat()
            },
            exclude_conn_id=conn_id
        )

        await self.send_to_connection(conn_id, EventType.CONNECTED, {
            "connection_id": conn_id,
            "user_id": user_id,
            "role": role,
            "student_ids": list(connection.student_ids),
            "session_ids": list(connection.session_ids),
            "server_time": datetime.utcnow().isoformat()
        })

        logger.info(f"WebSocket connected: {conn_id} (user={user_id}, role={role})")
        return conn_id

    def disconnect(self, conn_id: str):
        connection = self.connections.pop(conn_id, None)
        if not connection:
            return

        user_id = connection.user_id
        role = connection.role

        self.user_connections[user_id].discard(conn_id)
        if not self.user_connections[user_id]:
            del self.user_connections[user_id]

        self.role_rooms[role].discard(conn_id)

        for sid in connection.student_ids:
            self.student_rooms[sid].discard(conn_id)
            if not self.student_rooms[sid]:
                del self.student_rooms[sid]

        for sid in connection.session_ids:
            self.session_rooms[sid].discard(conn_id)
            if not self.session_rooms[sid]:
                del self.session_rooms[sid]

        asyncio.create_task(self.broadcast_to_student_rooms(
            student_ids=list(connection.student_ids),
            event=EventType.PRESENCE_UPDATE,
            data={
                "user_id": user_id,
                "role": role,
                "status": "offline",
                "timestamp": datetime.utcnow().isoformat()
            }
        ))

        logger.info(f"WebSocket disconnected: {conn_id} (user={user_id})")

    async def send_to_connection(self, conn_id: str, event: EventType, data: Dict[str, Any]):
        connection = self.connections.get(conn_id)
        if not connection:
            return False

        try:
            message = {
                "event": event.value,
                "data": data,
                "timestamp": datetime.utcnow().isoformat()
            }
            await connection.websocket.send_text(json.dumps(message))
            connection.last_activity = datetime.utcnow()
            return True
        except Exception as e:
            logger.warning(f"Failed to send to {conn_id}: {e}")
            self.disconnect(conn_id)
            return False

    async def send_to_user(self, user_id: int, event: EventType, data: Dict[str, Any]):
        conn_ids = self.user_connections.get(user_id, set())
        for conn_id in list(conn_ids):
            await self.send_to_connection(conn_id, event, data)

    async def broadcast_to_student_rooms(
        self,
        student_ids: List[int],
        event: EventType,
        data: Dict[str, Any],
        exclude_conn_id: Optional[str] = None
    ):
        target_conns = set()
        for sid in student_ids:
            target_conns.update(self.student_rooms.get(sid, set()))

        if exclude_conn_id:
            target_conns.discard(exclude_conn_id)

        for conn_id in target_conns:
            await self.send_to_connection(conn_id, event, data)

    async def broadcast_to_session(self, session_id: str, event: EventType, data: Dict[str, Any]):
        conn_ids = self.session_rooms.get(session_id, set())
        for conn_id in list(conn_ids):
            await self.send_to_connection(conn_id, event, data)

    async def broadcast_to_role(self, role: str, event: EventType, data: Dict[str, Any]):
        conn_ids = self.role_rooms.get(role, set())
        for conn_id in list(conn_ids):
            await self.send_to_connection(conn_id, event, data)

    async def broadcast_all(self, event: EventType, data: Dict[str, Any]):
        for conn_id in list(self.connections.keys()):
            await self.send_to_connection(conn_id, event, data)

    async def set_typing(self, room_type: str, room_id: str, user_id: int, is_typing: bool):
        room_key = f"{room_type}:{room_id}"
        if is_typing:
            self.typing_users[room_key][user_id] = datetime.utcnow()
            await self._broadcast_typing(room_type, room_id, user_id, True)
        else:
            self.typing_users[room_key].pop(user_id, None)
            await self._broadcast_typing(room_type, room_id, user_id, False)

    async def _broadcast_typing(self, room_type: str, room_id: str, user_id: int, is_typing: bool):
        event = EventType.TYPING_START if is_typing else EventType.TYPING_STOP
        data = {"room_type": room_type, "room_id": room_id, "user_id": user_id}

        if room_type == "student":
            await self.broadcast_to_student_rooms([int(room_id)], event, data)
        elif room_type == "session":
            await self.broadcast_to_session(room_id, event, data)

    def get_typing_users(self, room_type: str, room_id: str) -> List[int]:
        room_key = f"{room_type}:{room_id}"
        return list(self.typing_users.get(room_key, {}).keys())

    def get_user_connections(self, user_id: int) -> List[Connection]:
        return [self.connections[cid] for cid in self.user_connections.get(user_id, set())]

    def get_student_watchers(self, student_id: int) -> List[Connection]:
        return [self.connections[cid] for cid in self.student_rooms.get(student_id, set())]

    def get_session_watchers(self, session_id: str) -> List[Connection]:
        return [self.connections[cid] for cid in self.session_rooms.get(session_id, set())]

    def get_connection_count(self) -> int:
        return len(self.connections)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_connections": len(self.connections),
            "by_role": {role: len(conns) for role, conns in self.role_rooms.items()},
            "students_watched": len(self.student_rooms),
            "sessions_tracked": len(self.session_rooms),
            "users_connected": len(self.user_connections)
        }


manager = ConnectionManager()
