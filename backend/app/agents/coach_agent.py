from app.agents.data_agent import calculate_attendance, calculate_average_marks
from app.agents.ai_agent import generate_ai_response

def coach_response(message: str, student_id: int) -> str:
    """Provide AI-driven academic coaching based on student performance."""
    attendance = calculate_attendance(student_id)
    marks = calculate_average_marks(student_id)
    
    msg_lower = message.lower()
    
    base_rules = (
        "Rules for response:\n"
        "- Extremely short (5-6 lines max).\n"
        "- Friendly, non-technical tone for a parent.\n"
        "- Use 📘 for study tips and ⚠️ if attendance/marks are critically low.\n"
        "- Format clearly with short bullet points or steps.\n"
        "- Make it highly action-oriented.\n"
    )
    
    if "explain report" in msg_lower:
        prompt = (
            f"Explain this student's performance to their parent. "
            f"Attendance: {attendance:.1f}%, Average Marks: {marks:.1f}%. \n"
            f"{base_rules}"
            "Highlight what these numbers mean simply, and give 2 quick actionable tips."
        )
    elif "weak areas" in msg_lower:
        prompt = (
            f"Identify potential weak areas based on Attendance: {attendance:.1f}% and Marks: {marks:.1f}%. \n"
            f"{base_rules}"
            "Give 3 very short, encouraging bullet points on exactly where to focus first to improve."
        )
    elif "study plan" in msg_lower:
        prompt = (
            "You are an academic coach helping a parent improve their child's performance.\n"
            f"Attendance: {attendance:.1f}%, Marks: {marks:.1f}%\n"
            f"{base_rules}"
            "Task: Generate a simple, actionable study plan.\n"
            "Format:\n📘 Study Plan:\n1.\n2.\n3.\n4.\n5."
        )
    else:
        prompt = (
            f"Provide general, friendly academic coaching for a parent whose child has "
            f"Attendance: {attendance:.1f}% and Marks: {marks:.1f}%. \n"
            f"{base_rules}"
            "Keep it encouraging, and give 2 immediate action steps."
        )
        
    return generate_ai_response(prompt)
