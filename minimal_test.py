import requests

def test_simple():
    url = "http://localhost:8000/admissions-kiosk/session/create/test"
    headers = {"Content-Type": "application/json"}
    data = {"user_id": 123, "student_name": "Test Student"}
    
    try:
        response = requests.post(url, headers=headers, json=data)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_simple()
