import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

try:
    from google import genai

    client = None
    if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
        client = genai.Client(api_key=GEMINI_API_KEY)
    else:
        print("GEMINI_API_KEY not set, using fallback responses")
except ImportError:
    client = None
    print("google-genai not installed, using fallback responses")

MODEL_NAME = "gemini-3.5-flash-lite"

def generate_ai_response(prompt: str) -> str:
    """Generate an AI-powered response based on the prompt using Gemini."""
    if not client:
        # Fallback for testing when API key is missing
        return f"AI Insight: Based on your query '{prompt}', we recommend focusing on consistent study habits and regular attendance."

    try:
        response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        return response.text.strip()
    except Exception as e:
        print(f"Error calling Gemini API: {e}")
        return "I'm sorry, I'm having trouble connecting to my AI brain right now. Please try again in a moment."


def generate_ai_alert(risk_data: dict) -> str:
    """Generate a structured AI alert with Warning, Reason, and Fix Plan."""
    risk_type = risk_data.get("risk_type", "normal")
    attendance = risk_data.get("attendance", 0)
    marks = risk_data.get("marks", 0)

    if risk_type == "low_attendance":
        warning = "⚠️ ALERT: Low Attendance Detected!"
        reason = (
            f"Your child's attendance has dropped to {attendance:.1f}%. "
            "Regular attendance below 75% puts students at academic risk."
        )
        fix_plan = (
            "📋 Fix Plan:\n"
            "1. Ensure daily attendance for the next 2 weeks\n"
            "2. Communicate with class teacher about missed sessions\n"
            "3. Review and catch up on missed lessons immediately"
        )

    elif risk_type == "low_performance":
        warning = "📉 ALERT: Low Academic Performance!"
        reason = (
            f"Your child's average marks are {marks:.1f}%, which is below the passing threshold. "
            "Immediate academic support is recommended."
        )
        fix_plan = (
            "📋 Fix Plan:\n"
            "1. Schedule daily 1-hour revision sessions\n"
            "2. Focus on weak subjects and recent topics\n"
            "3. Request extra help from teachers or a tutor"
        )

    else:
        warning = "✅ All Clear — Student is on track!"
        reason = (
            f"Attendance: {attendance:.1f}% | Marks: {marks:.1f}%. "
            "Both are within healthy ranges. Keep it up!"
        )
        fix_plan = (
            "💡 Tips to stay ahead:\n"
            "1. Maintain consistency in attendance\n"
            "2. Challenge yourself with advanced topics\n"
            "3. Stay curious and keep learning!"
        )

    return f"{warning}\n\n🔍 Reason:\n{reason}\n\n{fix_plan}"
