"""
RAG Curriculum API Routes
Endpoints for asking curriculum questions with personalized answers
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.services.rag.service import curriculum_rag_service, CurriculumAnswer
from app.api.students import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/curriculum", tags=["curriculum-rag"])


class QuestionRequest(BaseModel):
    student_id: int
    question: str


class AnswerResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class AddDocumentRequest(BaseModel):
    file_path: str
    content: Optional[str] = None


@router.post("/ask", response_model=AnswerResponse)
async def ask_curriculum_question(request: QuestionRequest):
    """Ask a curriculum question and get a personalized answer"""
    try:
        answer = curriculum_rag_service.answer_question(request.student_id, request.question)
        return AnswerResponse(success=True, data=answer.to_dict())
    except Exception as e:
        logger.exception("Error answering curriculum question")
        return AnswerResponse(success=False, error=str(e))


@router.get("/ask")
async def ask_curriculum_question_get(student_id: int = Query(...), question: str = Query(...)):
    """Ask a curriculum question via GET (for simple testing)"""
    try:
        answer = curriculum_rag_service.answer_question(student_id, question)
        return AnswerResponse(success=True, data=answer.to_dict())
    except Exception as e:
        logger.exception("Error answering curriculum question")
        return AnswerResponse(success=False, error=str(e))


@router.post("/documents/add", dependencies=[Depends(require_admin)])
def add_curriculum_document(request: AddDocumentRequest):
    """Add a new curriculum document to the knowledge base"""
    try:
        success = curriculum_rag_service.add_curriculum_document(request.file_path, request.content)
        if success:
            return {"success": True, "message": "Document added successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to add document")
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error adding curriculum document")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_curriculum_stats():
    """Get curriculum vectorstore statistics"""
    try:
        stats = curriculum_rag_service.get_curriculum_stats()
        return {"success": True, "data": stats}
    except Exception as e:
        logger.exception("Error getting curriculum stats")
        return {"success": False, "error": str(e)}


@router.post("/rebuild", dependencies=[Depends(require_admin)])
def rebuild_vectorstore():
    """Rebuild the vectorstore from curriculum documents (admin only)"""
    try:
        curriculum_rag_service.rebuild_vectorstore()
        return {"success": True, "message": "Vectorstore rebuilt successfully"}
    except Exception as e:
        logger.exception("Error rebuilding vectorstore")
        raise HTTPException(status_code=500, detail=str(e))
