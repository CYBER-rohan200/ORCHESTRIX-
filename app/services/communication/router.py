"""
Communication Hub API Routes
Endpoints for 3-way messaging, threads, AI summaries
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.communication.service import (
    communication_service,
    ConversationThread,
    Message,
    ThreadParticipant,
    MessageType,
    ParticipantRole,
    ThreadType,
    AISummary
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/communication", tags=["communication"])


class CreateThreadRequest(BaseModel):
    title: str
    thread_type: str = "general"
    student_id: int
    participants: List[dict]  # [{"user_id": 1, "role": "teacher", "student_id": 2}]


class AddMessageRequest(BaseModel):
    thread_id: str
    sender_id: int
    sender_role: str
    content: str
    message_type: str = "text"
    media_url: Optional[str] = None
    reply_to: Optional[str] = None


class MarkReadRequest(BaseModel):
    thread_id: str
    user_id: int


class GenerateSummaryRequest(BaseModel):
    thread_id: str
    period_days: int = 7


@router.post("/threads")
async def create_thread(request: CreateThreadRequest):
    """Create a new conversation thread"""
    try:
        participants = [
            ThreadParticipant(
                user_id=p["user_id"],
                role=ParticipantRole(p["role"]),
                student_id=p.get("student_id")
            )
            for p in request.participants
        ]

        thread = communication_service.create_thread(
            title=request.title,
            thread_type=ThreadType(request.thread_type),
            student_id=request.student_id,
            participants=participants
        )

        return {"success": True, "data": communication_service._thread_to_dict(thread)}
    except Exception as e:
        logger.exception("Error creating thread")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/student/{student_id}")
async def get_threads_for_student(
    student_id: int,
    role: Optional[str] = Query(None, description="Filter by participant role")
):
    """Get all threads for a student"""
    try:
        threads = communication_service.get_threads_for_student(
            student_id,
            ParticipantRole(role) if role else None
        )
        return {"success": True, "data": [communication_service._thread_to_dict(t) for t in threads]}
    except Exception as e:
        logger.exception("Error getting threads")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/user/{user_id}")
async def get_threads_for_user(
    user_id: int,
    role: str = Query(..., description="Participant role")
):
    """Get all threads for a user"""
    try:
        threads = communication_service.get_threads_for_user(user_id, ParticipantRole(role))
        return {"success": True, "data": [communication_service._thread_to_dict(t) for t in threads]}
    except Exception as e:
        logger.exception("Error getting user threads")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/{thread_id}")
async def get_thread(thread_id: str):
    """Get a specific thread"""
    thread = communication_service.get_thread(thread_id)
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    return {"success": True, "data": communication_service._thread_to_dict(thread)}


@router.post("/messages")
async def add_message(request: AddMessageRequest):
    """Add a message to a thread"""
    try:
        message = communication_service.add_message(
            thread_id=request.thread_id,
            sender_id=request.sender_id,
            sender_role=ParticipantRole(request.sender_role),
            content=request.content,
            message_type=MessageType(request.message_type),
            media_url=request.media_url,
            reply_to=request.reply_to
        )

        if not message:
            raise HTTPException(status_code=400, detail="Could not add message (thread not found or unauthorized)")

        return {"success": True, "data": communication_service._message_to_dict(message)}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error adding message")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/{thread_id}/messages")
async def get_messages(
    thread_id: str,
    limit: int = Query(50, ge=1, le=100),
    before: Optional[str] = Query(None, description="ISO timestamp for pagination")
):
    """Get messages for a thread"""
    try:
        before_dt = datetime.fromisoformat(before) if before else None
        messages = communication_service.get_messages(thread_id, limit, before_dt)
        return {"success": True, "data": [communication_service._message_to_dict(m) for m in messages]}
    except Exception as e:
        logger.exception("Error getting messages")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/messages/read")
async def mark_as_read(request: MarkReadRequest):
    """Mark messages as read"""
    try:
        success = communication_service.mark_as_read(request.thread_id, request.user_id)
        return {"success": success}
    except Exception as e:
        logger.exception("Error marking as read")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/{thread_id}/unread/{user_id}")
async def get_unread_count(thread_id: str, user_id: int):
    """Get unread message count"""
    try:
        count = communication_service.get_unread_count(thread_id, user_id)
        return {"success": True, "data": {"unread_count": count}}
    except Exception as e:
        logger.exception("Error getting unread count")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/summary/generate")
async def generate_ai_summary(request: GenerateSummaryRequest):
    """Generate AI summary for a thread"""
    try:
        summary = communication_service.generate_ai_summary(request.thread_id, request.period_days)
        if not summary:
            raise HTTPException(status_code=404, detail="Thread not found or no messages to summarize")

        return {"success": True, "data": {
            "thread_id": summary.thread_id,
            "period_start": summary.period_start.isoformat(),
            "period_end": summary.period_end.isoformat(),
            "summary": summary.summary,
            "key_points": summary.key_points,
            "action_items": summary.action_items,
            "sentiment": summary.sentiment,
            "participants_involved": summary.participants_involved,
            "generated_at": summary.generated_at.isoformat()
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error generating AI summary")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/threads/{thread_id}/participants")
async def add_participant(thread_id: str, participant: dict):
    """Add a participant to a thread"""
    try:
        p = ThreadParticipant(
            user_id=participant["user_id"],
            role=ParticipantRole(participant["role"]),
            student_id=participant.get("student_id")
        )
        success = communication_service.add_participant(thread_id, p)
        return {"success": success}
    except Exception as e:
        logger.exception("Error adding participant")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/threads/{thread_id}/participants/{user_id}")
async def remove_participant(thread_id: str, user_id: int):
    """Remove a participant from a thread"""
    try:
        success = communication_service.remove_participant(thread_id, user_id)
        return {"success": success}
    except Exception as e:
        logger.exception("Error removing participant")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/threads/{thread_id}/archive")
async def archive_thread(thread_id: str):
    """Archive a thread"""
    try:
        success = communication_service.archive_thread(thread_id)
        return {"success": success}
    except Exception as e:
        logger.exception("Error archiving thread")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search")
async def search_messages(
    student_id: int = Query(...),
    query: str = Query(...),
    limit: int = Query(20, ge=1, le=50)
):
    """Search messages across threads"""
    try:
        results = communication_service.search_messages(student_id, query, limit)
        return {"success": True, "data": results}
    except Exception as e:
        logger.exception("Error searching messages")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/message-types")
async def get_message_types():
    return {"types": [{"value": m.value, "label": m.value.title()} for m in MessageType]}


@router.get("/participant-roles")
async def get_participant_roles():
    return {"roles": [{"value": r.value, "label": r.value.title()} for r in ParticipantRole]}


@router.get("/thread-types")
async def get_thread_types():
    return {"types": [{"value": t.value, "label": t.value.title()} for t in ThreadType]}
