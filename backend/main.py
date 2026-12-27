import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from db import supabase
from whatsapp_service import (
    send_whatsapp_message,
    send_whatsapp_media,
    send_certificate_delivery,
    update_delivery_status,
)
from app.agents.pdf_agent import generate_pdf
from app.agents.data_agent import get_student_id, calculate_attendance, calculate_average_marks, get_parent_phone, get_student_name
from whatsapp_service import send_whatsapp_media
from app.agents.insight_agent import detect_risk
from app.agents.ai_agent import generate_ai_alert
from app.graph import graph
from app.services.discovery_test_service import discovery_test_service
from app.services.learning_dna_certificate_service import (
    CertificateGenerationError,
    learning_dna_certificate_service,
)
from app.agents.learning_dna_agent import generate_learning_dna_profile
from app.api.admissions_kiosk import router as kiosk_router
from app.api.auth import router as auth_router
from app.api.students import router as student_router
from app.api.hub import router as hub_router
from fastapi.responses import FileResponse, RedirectResponse
from app.core.websockets.router import router as websocket_router
from app.services.predictive.router import router as predictive_router
from app.services.rag.router import router as curriculum_router
from app.services.gamification.router import router as gamification_router
from app.services.communication.router import router as communication_router
from app.services.learning_path.router import router as learning_path_router
from app.services.voice_whatsapp.router import router as voice_whatsapp_router
from app.services.ar_dna.router import router as ar_dna_router

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="ORCHESTRIX | Student learning platform", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_dir = Path(__file__).resolve().parent.parent / "frontend" / "public" / "static"
frontend_url = os.getenv("FRONTEND_URL", "").rstrip("/")
if not frontend_url and frontend_dir.is_dir():
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")
app.mount("/pdfs", StaticFiles(directory="pdfs"), name="pdfs")
app.mount("/audio", StaticFiles(directory="data/voice_whatsapp/audio"), name="audio")

# Include all routers
app.include_router(kiosk_router)
app.include_router(auth_router)
app.include_router(websocket_router)
app.include_router(predictive_router)
app.include_router(curriculum_router)
app.include_router(gamification_router)
app.include_router(communication_router)
app.include_router(learning_path_router)
app.include_router(voice_whatsapp_router)
app.include_router(ar_dna_router)

@app.head("/")
@app.get("/")
def read_root():
    if frontend_url:
        return RedirectResponse(frontend_url)
    if frontend_dir.is_dir():
        return FileResponse(frontend_dir / "login.html")
    return {"service": "ORCHESTRIX API"}

@app.get("/health")
@app.post("/health")
def health_check():
    return {"message": "API working", "services": {
        "websockets": "enabled",
        "predictive_analytics": "enabled",
        "curriculum_rag": "enabled",
        "gamification": "enabled",
        "communication_hub": "enabled",
        "learning_paths": "enabled",
        "voice_whatsapp": "enabled",
        "ar_dna": "enabled"
    }}

LOCKED_WHATSAPP_NUMBER = "+919398885042"


app.include_router(student_router)
app.include_router(hub_router)


class QueryRequest(BaseModel):
    user_id: int
    message: str

def generate_alert_message(risk_data: dict) -> str:
    risk_type = risk_data.get("risk_type")

    if risk_type == "low_attendance":
        return (
            "WARNING: Attendance is low! "
            f"Current attendance is {risk_data.get('attendance', 0):.1f}%. "
            "Please ensure consistent attendance to avoid falling behind."
        )
    elif risk_type == "low_performance":
        return (
            "NOTICE: Academic performance needs attention. "
            f"Average marks are currently {risk_data.get('marks', 0):.1f}%. "
            "We recommend reviewing recent topics and asking teachers for help."
        )
    else:
        return "All good! Attendance and performance are on track."

@app.post("/query")
def process_query(request: QueryRequest):
    try:
        result = graph.invoke({
            "user_id": request.user_id,
            "message": request.message
        })

        reply_text = result.get("response")

        # Send the response to WhatsApp
        student_id = get_student_id(request.user_id)
        phone = get_parent_phone(student_id)
        if phone:
            if reply_text and reply_text.startswith("PDF_REPORT:"):
                file_path = reply_text.split("PDF_REPORT:", 1)[1].strip()
                public_url = f"{os.getenv('PUBLIC_BASE_URL', 'https://1120-49-43-221-235.ngrok-free.app')}/{file_path.replace(chr(92), chr(47))}"
                send_whatsapp_media(
                    to=phone,
                    file_url=public_url,
                    message="Here is your child's Performance Summary Report 📄"
                )
            else:
                send_whatsapp_message(to=phone, message=reply_text)

        return {"reply": reply_text}
    except Exception as e:
        print(f"Error in /query: {e}")
        return {"reply": f"Internal Server Error: {str(e)}"}

def trigger_zero_anxiety(student_id: int) -> dict:
    """Detect risk for a student and send WhatsApp alert to the parent."""
    risk_data = detect_risk(student_id)
    alert_msg = generate_ai_alert(risk_data)

    phone = get_parent_phone(student_id)
    whatsapp_result = None

    if phone:
        whatsapp_result = send_whatsapp_message(to=phone, message=alert_msg)
        print(f"Alert sent to {phone}: {whatsapp_result}")
    else:
        print(f"No parent phone found for student {student_id}")

    return {
        "student_id": student_id,
        "risk_data": risk_data,
        "alert_message": alert_msg,
        "whatsapp_sent": whatsapp_result
    }

class TriggerAlertRequest(BaseModel):
    student_id: int


class DiscoveryTestStartRequest(BaseModel):
    subject: str = "Mixed"
    user_id: int
    parent_phone: str | None = None


class DiscoveryTestAnswerRequest(BaseModel):
    session_id: str
    question_id: str
    selected_option_id: str = Field(min_length=1, max_length=2)


class DiscoveryTestSubmitRequest(BaseModel):
    session_id: str


class LearningDNACertificateRequest(BaseModel):
    student_id: int
    student_name: str
    learning_profile: dict
    scores: dict[str, int]
    ai_summary: str
    access_level: str = "public"
    expires_in_seconds: int = 3600


class DiscoveryDeliveryRequest(BaseModel):
    session_id: str
    student_name: str
    parent_phone: str | None = None
    access_level: str = "private"
    expires_in_seconds: int = 3600

@app.post("/trigger-alert")
def trigger_alert(request: TriggerAlertRequest):
    result = trigger_zero_anxiety(request.student_id)
    return result

@app.post("/generate-pdf")
def create_pdf_report(payload: TriggerAlertRequest, req: Request):
    student_id = payload.student_id

    # Generate PDF (modular logic inside pdf_agent)
    file_path = generate_pdf(student_id)

    # Build public URL using PUBLIC_BASE_URL (ngrok tunnel) for WhatsApp media access
    base_url = os.getenv('PUBLIC_BASE_URL', 'https://1120-49-43-221-235.ngrok-free.app').rstrip("/")
    public_url = f"{base_url}/{file_path.replace(chr(92), chr(47))}"

    print(f"DEBUG generate-pdf: file_path={file_path}, base_url={base_url}, public_url={public_url}")

    # Send via WhatsApp
    parent_phone = get_parent_phone(student_id)
    whatsapp_result = None
    if parent_phone:
        whatsapp_result = send_whatsapp_media(to=parent_phone, file_url=public_url)
        print(f"Media alert sent to {parent_phone}: {whatsapp_result}")
    else:
        print(f"No parent phone found for student {student_id}")

    return {
        "message": "PDF submitted to Twilio" if whatsapp_result and whatsapp_result.get("success") else "PDF generated. Delivery unconfirmed.",
        "file_path": file_path,
        "public_url": str(req.base_url).rstrip("/") + "/" + file_path,
        "whatsapp_sent": whatsapp_result
    }

from app.api.family import install
install(app)

@app.get("/discovery-test/questions")
def get_discovery_seed_questions():
    try:
        return {"questions": discovery_test_service.get_seed_questions()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/discovery-test/start")
def start_discovery_test(payload: DiscoveryTestStartRequest):
    try:
        return discovery_test_service.start_test(
            user_id=payload.user_id,
            subject=payload.subject,
            parent_phone=LOCKED_WHATSAPP_NUMBER,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/discovery-test/answer")
def submit_discovery_answer(payload: DiscoveryTestAnswerRequest):
    try:
        return discovery_test_service.submit_answer(
            session_id=payload.session_id,
            question_id=payload.question_id,
            selected_option_id=payload.selected_option_id,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/discovery-test/submit")
def finalize_discovery_test(payload: DiscoveryTestSubmitRequest):
    try:
        return discovery_test_service.finalize_submission(payload.session_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/learning-dna/certificate")
def generate_learning_dna_certificate(payload: LearningDNACertificateRequest, req: Request):
    try:
        return learning_dna_certificate_service.generate_certificate(
            student_id=payload.student_id,
            student_name=payload.student_name,
            learning_profile=payload.learning_profile,
            scores=payload.scores,
            ai_summary=payload.ai_summary,
            base_url=str(req.base_url).rstrip("/"),
            access_level=payload.access_level,
            expires_in_seconds=payload.expires_in_seconds,
        )
    except CertificateGenerationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/learning-dna/certificate/download/{token}")
def download_private_learning_dna_certificate(token: str):
    try:
        file_path = learning_dna_certificate_service.resolve_private_download(token)
        return FileResponse(
            path=file_path,
            media_type="application/pdf",
            filename=file_path.split("\\")[-1].split("/")[-1],
        )
    except CertificateGenerationError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/discovery-test/complete-and-deliver")
def complete_discovery_and_deliver_certificate(payload: DiscoveryDeliveryRequest, req: Request):
    try:
        final_result = discovery_test_service.finalize_submission(payload.session_id)
        session_context = discovery_test_service.get_session_context(payload.session_id)
        learning_profile = generate_learning_dna_profile({"answers": session_context["answers"]})
        certificate = learning_dna_certificate_service.generate_certificate(
            student_id=session_context["user_id"],
            student_name=payload.student_name,
            learning_profile=learning_profile,
            scores=final_result["scores"],
            ai_summary=learning_profile["aptitude_narrative_summary"],
            base_url=str(req.base_url).rstrip("/"),
            access_level=payload.access_level,
            expires_in_seconds=payload.expires_in_seconds,
        )

        parent_phone = LOCKED_WHATSAPP_NUMBER

        callback_url = f"{str(req.base_url).rstrip('/')}/whatsapp-status-callback"
        delivery_mode = "media" if payload.access_level == "public" else "secure_link"
        whatsapp_result = send_certificate_delivery(
            to=parent_phone,
            student_name=payload.student_name,
            learning_archetype=learning_profile["learning_archetype"],
            delivery_mode=delivery_mode,
            file_url=certificate["download_url"],
            status_callback_url=callback_url,
        )

        return {
            "message": "Discovery test completed and certificate delivery initiated.",
            "session_id": payload.session_id,
            "learning_profile": learning_profile,
            "certificate": certificate,
            "whatsapp_delivery": whatsapp_result,
        }
    except CertificateGenerationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/whatsapp-status-callback")
async def whatsapp_status_callback(request: Request):
    form = await request.form()
    message_sid = form.get("MessageSid")
    status = form.get("MessageStatus")
    error_code = form.get("ErrorCode")
    error_message = form.get("ErrorMessage")
    if message_sid and status:
        update_delivery_status(
            message_sid=message_sid,
            status=status,
            error_code=error_code,
            error_message=error_message,
        )
    return {"ok": True}

