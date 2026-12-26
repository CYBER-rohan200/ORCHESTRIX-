"""
WebSocket API Routes
Handles connection lifecycle, subscriptions, and real-time events
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException
from pydantic import BaseModel

from app.core.websockets.manager import manager, EventType, Connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["websockets"])


class WSConnectRequest(BaseModel):
    user_id: int
    role: str  # "parent", "teacher", "student", "admin"
    student_ids: List[int] = []
    session_ids: List[str] = []


@router.websocket("/connect")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: int = Query(..., description="User ID"),
    role: str = Query(..., description="Role: parent, teacher, student, admin"),
    student_ids: str = Query("", description="Comma-separated student IDs to monitor"),
    session_ids: str = Query("", description="Comma-separated session IDs to track"),
):
    """
    Main WebSocket endpoint for real-time updates.
    
    Query params:
    - user_id: Required user ID
    - role: Required role (parent, teacher, student, admin)
    - student_ids: Optional comma-separated list of student IDs to monitor
    - session_ids: Optional comma-separated list of kiosk session IDs to track
    """
    parsed_student_ids = [int(s) for s in student_ids.split(",") if s.strip()]
    parsed_session_ids = [s for s in session_ids.split(",") if s.strip()]

    conn_id = await manager.connect(
        websocket=websocket,
        user_id=user_id,
        role=role,
        student_ids=parsed_student_ids,
        session_ids=parsed_session_ids
    )

    try:
        while True:
            data = await websocket.receive_text()
            await handle_ws_message(conn_id, user_id, role, data)
    except WebSocketDisconnect:
        manager.disconnect(conn_id)
    except Exception as e:
        logger.error(f"WebSocket error for {conn_id}: {e}")
        manager.disconnect(conn_id)


async def handle_ws_message(conn_id: str, user_id: int, role: str, raw_data: str):
    """Handle incoming WebSocket messages from clients"""
    import json
    try:
        message = json.loads(raw_data)
        msg_type = message.get("type")
        payload = message.get("payload", {})

        if msg_type == "ping":
            await manager.send_to_connection(conn_id, EventType.NOTIFICATION, {"type": "pong"})

        elif msg_type == "subscribe_student":
            student_id = payload.get("student_id")
            if student_id:
                # Add to student room
                conn = manager.connections.get(conn_id)
                if conn:
                    conn.student_ids.add(student_id)
                    manager.student_rooms[student_id].add(conn_id)
                await manager.send_to_connection(conn_id, EventType.NOTIFICATION, {
                    "type": "subscribed",
                    "student_id": student_id
                })

        elif msg_type == "unsubscribe_student":
            student_id = payload.get("student_id")
            if student_id:
                conn = manager.connections.get(conn_id)
                if conn:
                    conn.student_ids.discard(student_id)
                    manager.student_rooms[student_id].discard(conn_id)
                await manager.send_to_connection(conn_id, EventType.NOTIFICATION, {
                    "type": "unsubscribed",
                    "student_id": student_id
                })

        elif msg_type == "subscribe_session":
            session_id = payload.get("session_id")
            if session_id:
                conn = manager.connections.get(conn_id)
                if conn:
                    conn.session_ids.add(session_id)
                    manager.session_rooms[session_id].add(conn_id)
                await manager.send_to_connection(conn_id, EventType.NOTIFICATION, {
                    "type": "subscribed",
                    "session_id": session_id
                })

        elif msg_type == "typing_start":
            room_type = payload.get("room_type", "student")
            room_id = payload.get("room_id")
            if room_id:
                await manager.set_typing(room_type, room_id, user_id, True)

        elif msg_type == "typing_stop":
            room_type = payload.get("room_type", "student")
            room_id = payload.get("room_id")
            if room_id:
                await manager.set_typing(room_type, room_id, user_id, False)

        elif msg_type == "mark_read":
            # For communication hub - mark messages as read
            thread_id = payload.get("thread_id")
            message_ids = payload.get("message_ids", [])
            # Broadcast read receipt to thread participants
            await manager.send_to_connection(conn_id, EventType.NOTIFICATION, {
                "type": "read_receipt_sent",
                "thread_id": thread_id
            })

        else:
            await manager.send_to_connection(conn_id, EventType.ERROR, {
                "message": f"Unknown message type: {msg_type}"
            })

    except json.JSONDecodeError:
        await manager.send_to_connection(conn_id, EventType.ERROR, {
            "message": "Invalid JSON"
        })
    except Exception as e:
        logger.error(f"Error handling WS message: {e}")
        await manager.send_to_connection(conn_id, EventType.ERROR, {
            "message": str(e)
        })


@router.get("/stats")
async def websocket_stats():
    """Get WebSocket connection statistics"""
    return manager.get_stats()


@router.post("/broadcast")
async def broadcast_event(
    event: str,
    data: dict,
    role: Optional[str] = None,
    student_ids: Optional[List[int]] = None,
    session_id: Optional[str] = None
):
    """
    Broadcast an event to connections (admin/testing endpoint).
    Requires authentication in production.
    """
    event_type = EventType(event)

    if session_id:
        await manager.broadcast_to_session(session_id, event_type, data)
    elif student_ids:
        await manager.broadcast_to_student_rooms(student_ids, event_type, data)
    elif role:
        await manager.broadcast_to_role(role, event_type, data)
    else:
        await manager.broadcast_all(event_type, data)

    return {"success": True, "message": f"Broadcasted {event}"}
