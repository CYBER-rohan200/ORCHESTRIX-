import logging
from typing import Any, TypedDict
from langgraph.graph import StateGraph, END

from app.agents.intent_agent import detect_intent
from app.agents.data_agent import get_student_id, calculate_attendance, calculate_average_marks
from app.agents.insight_agent import detect_risk
from app.agents.ai_agent import generate_ai_response
from app.agents.coach_agent import coach_response
from app.agents.admissions_agent import (
    run_discovery_test,
    analyze_discovery_profile,
    generate_admissions_pdf,
    deliver_admissions_pdf,
)

logger = logging.getLogger(__name__)
ADMISSIONS_MAX_RETRIES = 2

# Define the state schema
class GraphState(TypedDict, total=False):
    user_id: int
    message: str
    intent: str
    student_id: int
    response: str
    flow: str
    flow_error: str
    admissions_input: dict[str, Any]
    admissions_discovery: dict[str, Any]
    admissions_profile: dict[str, Any]
    admissions_pdf_path: str
    admissions_pdf_url: str
    admissions_delivery: dict[str, Any]
    admissions_parent_phone: str
    admissions_retry_counts: dict[str, int]
    admissions_status: str
    admissions_test_mode: bool
    admissions_mock_pdf_path: str
    base_url: str


# --- Node Functions ---

def start_router_node(state: GraphState) -> dict:
    message = (state.get("message") or "").lower()
    explicit_flow = state.get("flow")
    if explicit_flow == "admissions_kiosk":
        return {"flow": "admissions_kiosk"}
    if any(keyword in message for keyword in ("admission", "kiosk", "discovery test", "learning dna")):
        return {"flow": "admissions_kiosk"}
    return {"flow": "reactive_query"}


def intent_node(state: GraphState) -> dict:
    intent = detect_intent(state["message"])
    return {"intent": intent}


def data_node(state: GraphState) -> dict:
    student_id = get_student_id(state["user_id"])
    return {"student_id": student_id}


def decision_node(state: GraphState) -> dict:
    # This node just passes through; routing is handled by the conditional edge
    return {}


def attendance_node(state: GraphState) -> dict:
    attendance = calculate_attendance(state["student_id"])
    return {"response": f"Attendance is {attendance}%"}


def marks_node(state: GraphState) -> dict:
    marks = calculate_average_marks(state["student_id"])
    return {"response": f"Marks are {marks}%"}


def insight_node(state: GraphState) -> dict:
    from app.agents.ai_agent import generate_ai_alert
    risk_data = detect_risk(state["student_id"])
    return {"response": generate_ai_alert(risk_data)}

def coach_node(state: GraphState) -> dict:
    response = coach_response(state["message"], state["student_id"])
    return {"response": response}


def ai_node(state: GraphState) -> dict:
    ai_reply = generate_ai_response(state["response"])
    return {"response": ai_reply}


# --- Admissions Flow Helpers ---
def _increment_retry(state: GraphState, stage: str) -> dict[str, int]:
    retries = dict(state.get("admissions_retry_counts", {}))
    retries[stage] = retries.get(stage, 0) + 1
    return retries


def _stage_failed(state: GraphState, stage: str, error: Exception) -> dict[str, Any]:
    retries = _increment_retry(state, stage)
    logger.exception("Admissions stage failed", extra={"stage": stage, "error": str(error)})
    return {
        "admissions_retry_counts": retries,
        "admissions_status": f"{stage}_failed",
        "flow_error": str(error),
    }


def discovery_test_node(state: GraphState) -> dict:
    try:
        payload = state.get("admissions_input", {})
        discovery_data = run_discovery_test(payload)
        return {
            "admissions_discovery": discovery_data,
            "admissions_parent_phone": discovery_data.get("parent_phone"),
            "admissions_status": "discovery_completed",
            "flow_error": "",
        }
    except Exception as error:
        return _stage_failed(state, "discovery", error)


def profile_analysis_node(state: GraphState) -> dict:
    try:
        discovery_data = state.get("admissions_discovery", {})
        profile = analyze_discovery_profile(discovery_data)
        return {
            "admissions_profile": profile,
            "admissions_status": "profile_completed",
            "flow_error": "",
        }
    except Exception as error:
        return _stage_failed(state, "profile", error)


def pdf_generation_node(state: GraphState) -> dict:
    try:
        student_id = state.get("student_id", state.get("user_id", 0))
        profile = state.get("admissions_profile", {})
        test_mode = bool(state.get("admissions_test_mode", False))
        file_path = generate_admissions_pdf(
            student_id=student_id,
            profile=profile,
            test_mode=test_mode,
            mock_pdf_path=state.get("admissions_mock_pdf_path"),
        )
        base_url = (state.get("base_url") or "").rstrip("/")
        pdf_url = file_path
        if base_url and not file_path.startswith(("http://", "https://")):
            pdf_url = f"{base_url}/{file_path.replace('\\', '/')}"

        return {
            "admissions_pdf_path": file_path,
            "admissions_pdf_url": pdf_url,
            "admissions_status": "pdf_completed",
            "flow_error": "",
        }
    except Exception as error:
        return _stage_failed(state, "pdf", error)


def whatsapp_delivery_node(state: GraphState) -> dict:
    try:
        student_id = state.get("student_id", state.get("user_id", 0))
        result = deliver_admissions_pdf(
            student_id=student_id,
            pdf_url=state.get("admissions_pdf_url", state.get("admissions_pdf_path", "")),
            parent_phone=state.get("admissions_parent_phone"),
            test_mode=bool(state.get("admissions_test_mode", False)),
        )
        return {
            "admissions_delivery": result,
            "admissions_status": "completed",
            "response": "Admissions Learning DNA report generated and delivered successfully.",
            "flow_error": "",
        }
    except Exception as error:
        return _stage_failed(state, "delivery", error)


def admissions_fallback_node(state: GraphState) -> dict:
    error_text = state.get("flow_error") or "Admissions workflow failed."
    logger.error("Admissions flow fallback reached", extra={"error": error_text})
    return {
        "admissions_status": "failed",
        "response": f"Admissions workflow failed: {error_text}",
    }


# --- Routing Function ---
def route_by_flow(state: GraphState) -> str:
    flow = state.get("flow", "reactive_query")
    if flow == "admissions_kiosk":
        return "discovery_test_node"
    return "intent_node"


def route_by_intent(state: GraphState) -> str:
    intent = state.get("intent", "general")
    if intent == "attendance":
        return "attendance_node"
    elif intent == "marks":
        return "marks_node"
    elif intent == "overall":
        return "insight_node"
    elif intent == "coaching":
        return "coach_node"
    elif intent == "pdf_report":
        return "pdf_node"
    else:
        return "coach_node"  # Route general queries to the AI Coach


def _route_with_retry(
    state: GraphState,
    stage: str,
    success_status: str,
    success_node: str,
) -> str:
    if state.get("admissions_status") == success_status:
        return success_node
    retries = state.get("admissions_retry_counts", {}).get(stage, 0)
    if retries < ADMISSIONS_MAX_RETRIES:
        return f"{stage}_retry"
    return "admissions_fallback_node"


def route_after_discovery(state: GraphState) -> str:
    return _route_with_retry(state, "discovery", "discovery_completed", "profile_analysis_node")


def route_after_profile(state: GraphState) -> str:
    return _route_with_retry(state, "profile", "profile_completed", "pdf_generation_node")


def route_after_pdf(state: GraphState) -> str:
    return _route_with_retry(state, "pdf", "pdf_completed", "whatsapp_delivery_node")


def route_after_delivery(state: GraphState) -> str:
    if state.get("admissions_status") == "completed":
        return "end"
    retries = state.get("admissions_retry_counts", {}).get("delivery", 0)
    if retries < ADMISSIONS_MAX_RETRIES:
        return "delivery_retry"
    return "admissions_fallback_node"


# --- Build the Graph ---

from app.agents.pdf_agent import generate_pdf

def pdf_node(state: GraphState) -> dict:
    from app.agents.data_agent import get_parent_phone
    student_id = state["student_id"]
    file_path = generate_pdf(student_id)
    return {"response": f"PDF_REPORT:{file_path}"}

def build_graph():
    workflow = StateGraph(GraphState)

    # Root router node
    workflow.add_node("start_router_node", start_router_node)

    # Add nodes
    workflow.add_node("intent_node", intent_node)
    workflow.add_node("data_node", data_node)
    workflow.add_node("decision_node", decision_node)
    workflow.add_node("attendance_node", attendance_node)
    workflow.add_node("marks_node", marks_node)
    workflow.add_node("insight_node", insight_node)
    workflow.add_node("coach_node", coach_node)
    workflow.add_node("ai_node", ai_node)
    workflow.add_node("pdf_node", pdf_node)
    workflow.add_node("discovery_test_node", discovery_test_node)
    workflow.add_node("profile_analysis_node", profile_analysis_node)
    workflow.add_node("pdf_generation_node", pdf_generation_node)
    workflow.add_node("whatsapp_delivery_node", whatsapp_delivery_node)
    workflow.add_node("admissions_fallback_node", admissions_fallback_node)

    # Set entry point
    workflow.set_entry_point("start_router_node")

    workflow.add_conditional_edges(
        "start_router_node",
        route_by_flow,
        {
            "intent_node": "intent_node",
            "discovery_test_node": "discovery_test_node",
        },
    )

    # Connect nodes: intent → data → decision
    workflow.add_edge("intent_node", "data_node")
    workflow.add_edge("data_node", "decision_node")

    # Decision routes to nodes
    workflow.add_conditional_edges(
        "decision_node",
        route_by_intent,
        {
            "attendance_node": "attendance_node",
            "marks_node": "marks_node",
            "insight_node": "insight_node",
            "coach_node": "coach_node",
            "pdf_node": "pdf_node",
        }
    )

    # Termination points
    workflow.add_edge("attendance_node", END)
    workflow.add_edge("marks_node", END)
    workflow.add_edge("pdf_node", END)

    # insight goes to ai_node for formatting
    workflow.add_edge("insight_node", END)
    
    # coach_node already calls generate_ai_response, so it can go to END
    # Alternatively, keep it consistent and go to ai_node if preferred,
    # but the prompt said coach_response should use generate_ai_response.
    workflow.add_edge("coach_node", END)
    workflow.add_edge("ai_node", END)
    workflow.add_conditional_edges(
        "discovery_test_node",
        route_after_discovery,
        {
            "profile_analysis_node": "profile_analysis_node",
            "discovery_retry": "discovery_test_node",
            "admissions_fallback_node": "admissions_fallback_node",
        },
    )
    workflow.add_conditional_edges(
        "profile_analysis_node",
        route_after_profile,
        {
            "pdf_generation_node": "pdf_generation_node",
            "profile_retry": "profile_analysis_node",
            "admissions_fallback_node": "admissions_fallback_node",
        },
    )
    workflow.add_conditional_edges(
        "pdf_generation_node",
        route_after_pdf,
        {
            "whatsapp_delivery_node": "whatsapp_delivery_node",
            "pdf_retry": "pdf_generation_node",
            "admissions_fallback_node": "admissions_fallback_node",
        },
    )
    workflow.add_conditional_edges(
        "whatsapp_delivery_node",
        route_after_delivery,
        {
            "end": END,
            "delivery_retry": "whatsapp_delivery_node",
            "admissions_fallback_node": "admissions_fallback_node",
        },
    )
    workflow.add_edge("admissions_fallback_node", END)

    return workflow.compile()


# Compiled graph ready for use
graph = build_graph()
