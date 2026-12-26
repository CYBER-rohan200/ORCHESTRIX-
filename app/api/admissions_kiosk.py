"""
Integrated Admissions Kiosk API Routes

Production-ready REST API endpoints for the complete admissions kiosk workflow.
Provides comprehensive error handling, validation, and response formatting.
"""

from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, validator
from typing import Any, Dict, List, Optional
import logging

from app.services.admissions_kiosk_service import (
    admissions_kiosk_service,
    KioskWorkflowError,
    KioskWorkflowStatus,
    DeliveryMode
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admissions-kiosk", tags=["admissions-kiosk"])


# Pydantic Models for Request/Response Validation

class KioskSessionCreate(BaseModel):
    user_id: int = Field(..., ge=1, description="Student ID")
    student_name: str = Field(..., min_length=1, max_length=100, description="Student full name")
    parent_phone: Optional[str] = Field(None, description="Parent WhatsApp number")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")

    @validator('parent_phone')
    def validate_phone(cls, v):
        if v and not v.startswith('+'):
            raise ValueError('Phone number must start with + and include country code')
        return v


class DiscoveryAnswerSubmit(BaseModel):
    session_id: str = Field(..., description="Kiosk session ID")
    question_id: str = Field(..., description="Question being answered")
    selected_option_id: str = Field(..., min_length=1, max_length=2, description="Selected option")


class CertificateGeneration(BaseModel):
    session_id: str = Field(..., description="Kiosk session ID")
    access_level: str = Field("public", pattern="^(public|private)$", description="Certificate access level")
    expires_in_seconds: int = Field(3600, ge=60, le=86400, description="Certificate expiration time")


class CertificateDelivery(BaseModel):
    session_id: str = Field(..., description="Kiosk session ID")
    delivery_mode: str = Field("secure_link", pattern="^(secure_link|media)$", description="Delivery method")
    status_callback_url: Optional[str] = Field(None, description="WhatsApp status callback URL")


class CompleteWorkflow(BaseModel):
    user_id: int = Field(..., ge=1, description="Student ID")
    student_name: str = Field(..., min_length=1, max_length=100, description="Student full name")
    parent_phone: Optional[str] = Field(None, description="Parent WhatsApp number")
    simulated_answers: Optional[List[str]] = Field(None, max_items=5, description="Simulated answers for testing")
    delivery_mode: str = Field("secure_link", pattern="^(secure_link|media)$", description="Delivery method")


# Response Models

class APIResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error_code: Optional[str] = None


class SessionStatusResponse(BaseModel):
    session_id: str
    user_id: int
    student_name: str
    workflow_status: str
    created_at: float
    updated_at: float
    has_discovery_session: bool
    has_learning_profile: bool
    has_certificate: bool
    has_delivery: bool
    error_count: int
    metadata: Dict[str, Any]


# Error Handler Decorator

import functools

def handle_kiosk_errors(func):
    """Decorator to handle kiosk workflow errors consistently"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except KioskWorkflowError as e:
            logger.error(f"Kiosk workflow error: {e.message} (Session: {e.session_id}, Code: {e.error_code})")
            raise HTTPException(
                status_code=400,
                detail={
                    "error": e.message,
                    "error_code": e.error_code,
                    "session_id": e.session_id
                }
            )
        except Exception as e:
            logger.exception("Unexpected error in kiosk API")
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "Internal server error",
                    "error_code": "INTERNAL_ERROR"
                }
            )
    return wrapper


# API Endpoints

@router.post("/session/create", response_model=APIResponse)
@handle_kiosk_errors
def create_kiosk_session(request: KioskSessionCreate):
    """
    Create a new admissions kiosk session
    
    Initializes a complete workflow session for discovery testing,
    profile generation, and certificate delivery.
    """
    result = admissions_kiosk_service.create_kiosk_session(
        user_id=request.user_id,
        student_name=request.student_name,
        parent_phone=request.parent_phone,
        metadata=request.metadata
    )
    
    return APIResponse(
        success=True,
        message="Kiosk session created successfully",
        data={
            "session_id": result["session_id"],
            "status": result["status"]
        }
    )


@router.post("/discovery/start", response_model=APIResponse)
@handle_kiosk_errors
def start_discovery_test(session_id: str, subject: str = "Mixed"):
    """
    Start the discovery test for a kiosk session
    
    Initializes an adaptive 5-question assessment that evaluates
    learning aptitude across multiple dimensions.
    """
    result = admissions_kiosk_service.start_discovery_test(session_id, subject)
    
    return APIResponse(
        success=True,
        message="Discovery test started successfully",
        data={
            "discovery_session_id": result["discovery_session_id"],
            "kiosk_session_id": result["kiosk_session_id"],
            "status": result["status"],
            "test_data": result.get("test_data")
        }
    )


@router.post("/discovery/answer", response_model=APIResponse)
@handle_kiosk_errors
def submit_discovery_answer(request: DiscoveryAnswerSubmit):
    """
    Submit an answer for the discovery test
    
    Processes each answer and adapts subsequent questions based on performance.
    Automatically completes the test after 5 questions.
    """
    result = admissions_kiosk_service.submit_discovery_answer(
        session_id=request.session_id,
        question_id=request.question_id,
        selected_option_id=request.selected_option_id
    )
    
    return APIResponse(
        success=True,
        message="Answer submitted successfully",
        data={
            "session_id": result["session_id"],
            "test_completed": result["test_completed"],
            "next_question": result.get("next_question"),
            "results": result.get("results")
        }
    )


@router.post("/profile/generate", response_model=APIResponse)
@handle_kiosk_errors
def generate_learning_profile(session_id: str):
    """
    Generate Learning DNA profile from completed test
    
    Uses AI analysis to create a comprehensive learning profile including
    strengths, growth areas, and personalized recommendations.
    """
    result = admissions_kiosk_service.generate_learning_profile(session_id)
    
    return APIResponse(
        success=True,
        message="Learning profile generated successfully",
        data={
            "session_id": result["session_id"],
            "learning_profile": result["learning_profile"],
            "status": result["status"]
        }
    )


@router.post("/certificate/generate", response_model=APIResponse)
@handle_kiosk_errors
def generate_certificate(request: CertificateGeneration, req: Request):
    """
    Generate Learning DNA certificate
    
    Creates a professional PDF certificate with learning profile,
    scores, and QR code for dashboard access.
    """
    # Get base URL for certificate links
    base_url = str(req.base_url).rstrip("/")
    
    result = admissions_kiosk_service.generate_certificate(
        session_id=request.session_id,
        access_level=request.access_level,
        expires_in_seconds=request.expires_in_seconds,
        request=req
    )
    
    return APIResponse(
        success=True,
        message="Certificate generated successfully",
        data={
            "session_id": result["session_id"],
            "certificate": result["certificate"],
            "status": result["status"]
        }
    )


@router.post("/certificate/deliver", response_model=APIResponse)
@handle_kiosk_errors
def deliver_certificate(request: CertificateDelivery, req: Request):
    """
    Deliver certificate via WhatsApp
    
    Sends the generated certificate to the parent's WhatsApp number
    using either secure link or media attachment.
    """
    # Get callback URL
    callback_url = f"{str(req.base_url).rstrip('/')}/whatsapp-status-callback"
    if request.status_callback_url:
        callback_url = request.status_callback_url
    
    # FORCE media delivery as requested by user
    request.delivery_mode = "media"
    
    result = admissions_kiosk_service.deliver_certificate(
        session_id=request.session_id,
        delivery_mode=request.delivery_mode,
        status_callback_url=callback_url
    )
    
    return APIResponse(
        success=True,
        message="Certificate delivery initiated",
        data={
            "session_id": result["session_id"],
            "delivery": result["delivery"],
            "status": result["status"]
        }
    )


@router.post("/workflow/complete", response_model=APIResponse)
@handle_kiosk_errors
def run_complete_workflow(request: CompleteWorkflow, req: Request):
    """
    Run the complete kiosk workflow end-to-end
    
    Executes the entire process from test start to certificate delivery
    in a single API call. Ideal for testing and demos.
    """
    callback_url = f"{str(req.base_url).rstrip('/')}/whatsapp-status-callback"
    
    # FORCE media delivery as requested by user
    request.delivery_mode = "media"
    
    result = admissions_kiosk_service.run_complete_workflow(
        user_id=request.user_id,
        student_name=request.student_name,
        parent_phone=request.parent_phone,
        simulated_answers=request.simulated_answers,
        delivery_mode=request.delivery_mode,
        request=req
    )
    
    if result["success"]:
        return APIResponse(
            success=True,
            message="Complete workflow executed successfully",
            data=result
        )
    else:
        return APIResponse(
            success=False,
            message="Workflow execution failed",
            data={"error": result["error"]},
            error_code="WORKFLOW_FAILED"
        )


@router.get("/session/{session_id}/status", response_model=SessionStatusResponse)
@handle_kiosk_errors
def get_session_status(session_id: str):
    """
    Get current status and state of a kiosk session
    
    Returns comprehensive session information including workflow progress,
    generated artifacts, and error history.
    """
    status = admissions_kiosk_service.get_session_status(session_id)
    
    return SessionStatusResponse(**status)


@router.get("/session/{session_id}/delivery-logs")
@handle_kiosk_errors
def get_delivery_logs(session_id: str):
    """
    Get delivery logs for a session
    
    Returns detailed delivery history including timestamps,
    status updates, and error information.
    """
    logs = admissions_kiosk_service.get_delivery_logs(session_id)
    
    return APIResponse(
        success=True,
        message="Delivery logs retrieved successfully",
        data={
            "session_id": session_id,
            "logs": logs,
            "log_count": len(logs)
        }
    )


@router.get("/certificate/download/{token}")
@handle_kiosk_errors
def download_certificate(token: str):
    """
    Download certificate using private token
    
    Secure endpoint for downloading certificates with private access tokens.
    Validates token expiration and file existence.
    """
    try:
        from app.services.learning_dna_certificate_service import learning_dna_certificate_service
        
        file_path = learning_dna_certificate_service.resolve_private_download(token)
        
        return FileResponse(
            path=file_path,
            media_type="application/pdf",
            filename=file_path.split("\\")[-1].split("/")[-1],
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error": str(e),
                "error_code": "CERTIFICATE_NOT_FOUND"
            }
        )


@router.post("/admin/cleanup", response_model=APIResponse)
@handle_kiosk_errors
def cleanup_expired_sessions():
    """
    Clean up expired sessions (Admin only)
    
    Removes expired sessions from memory and returns cleanup statistics.
    Should be called periodically by a background job.
    """
    cleaned_count = admissions_kiosk_service.cleanup_expired_sessions()
    
    return APIResponse(
        success=True,
        message=f"Cleaned up {cleaned_count} expired sessions",
        data={
            "cleaned_sessions": cleaned_count,
            "timestamp": admissions_kiosk_service._cleanup_interval
        }
    )


@router.get("/health", response_model=APIResponse)
def health_check():
    """
    Health check endpoint for the kiosk service
    
    Returns service status and basic statistics.
    """
    try:
        session_count = len(admissions_kiosk_service._sessions)
        
        return APIResponse(
            success=True,
            message="Kiosk service is healthy",
            data={
                "active_sessions": session_count,
                "service_status": "operational",
                "supported_workflows": [
                    "discovery_test",
                    "learning_profile",
                    "certificate_generation",
                    "whatsapp_delivery"
                ]
            }
        )
        
    except Exception as e:
        logger.exception("Health check failed")
        return APIResponse(
            success=False,
            message="Service health check failed",
            error_code="HEALTH_CHECK_FAILED"
        )
