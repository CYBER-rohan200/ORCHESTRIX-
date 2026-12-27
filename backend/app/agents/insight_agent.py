from app.agents.data_agent import calculate_attendance, calculate_average_marks

def detect_risk(student_id):
    attendance = calculate_attendance(student_id)
    marks = calculate_average_marks(student_id)
    
    if attendance < 75:
        risk_type = "low_attendance"
    elif marks < 40:
        risk_type = "low_performance"
    else:
        risk_type = "normal"
        
    return {
        "attendance": attendance,
        "marks": marks,
        "risk_type": risk_type
    }
