from db import supabase

LOCKED_WHATSAPP_NUMBER = "+919398885042"

def get_student_id(user_id: int):
    """Fetch the student_id for a given user_id. Fallback to user_id if no parent link is found."""
    try:
        # Check if the user_id is a parent linked to a student
        response = supabase.table("parent_student_link").select("student_id").eq("parent_id", user_id).execute()
        if response.data and len(response.data) > 0:
            return response.data[0].get("student_id")
            
        # Fallback: Assume the user_id IS the student_id (useful for direct student testing)
        return user_id
    except Exception as e:
        print(f"Error fetching student_id: {e}")
    return user_id

def calculate_attendance(student_id):
    print("Student ID:", student_id)

    response = supabase.table("attendance")\
        .select("*")\
        .eq("student_id", student_id)\
        .execute()

    records = response.data



    if not records:
        return 0

    present = sum(1 for r in records if r["status"] == "PRESENT")
    late = sum(1 for r in records if r["status"] == "LATE")
    total = len(records)

    return round(((present + late) / total) * 100, 1)

def calculate_average_marks(student_id):
    try:
        response = supabase.table("assignment_submission")\
            .select("*")\
            .eq("student_id", student_id)\
            .execute()
    except Exception:
        response = supabase.table("assignment_submission")\
            .select("*")\
            .eq("user_id", student_id)\
            .execute()

    records = response.data



    if not records:
        return 0

    avg = sum((r.get("marks") or r.get("percentage") or 0) for r in records) / len(records)
    return avg

def get_parent_phone(student_id: int) -> str | None:
    """Fetch the parent's phone number linked to a student.

    All WhatsApp delivery is locked to +919398885042 per user requirement.
    """
    return LOCKED_WHATSAPP_NUMBER

def get_student_name(student_id: int) -> str:
    """Fetch the student's full name from the users table."""
    try:
        profile = supabase.table("user_profiles").select("full_name").eq("id", student_id).execute()
        if profile.data and profile.data[0].get("full_name"):
            return profile.data[0]["full_name"]
        response = supabase.table("users").select("username").eq("id", student_id).execute()
        if response.data:
            return response.data[0].get("username", "Student")
    except Exception as e:
        print(f"Error fetching student name: {e}")
    return "Student"
