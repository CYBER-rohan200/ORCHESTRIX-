def detect_intent(message: str) -> str:
    msg_lower = message.lower()
    if any(kw in msg_lower for kw in ["pdf", "report", "summary", "certificate", "document"]):
        return "pdf_report"
    elif "attendance" in msg_lower:
        return "attendance"
    elif "marks" in msg_lower or "score" in msg_lower:
        return "marks"
    elif "status" in msg_lower or "overall" in msg_lower or "performance" in msg_lower:
        return "overall"
    elif any(kw in msg_lower for kw in ["explain report", "weak areas", "study plan", "plan", "improve"]):
        return "coaching"
    else:
        return "general"
