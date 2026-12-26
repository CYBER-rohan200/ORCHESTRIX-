"""
Test API directly without curl issues
"""

import urllib.request
import json

def test_session_creation():
    """Test session creation API"""
    url = "http://localhost:8000/admissions-kiosk/session/create"
    headers = {"Content-Type": "application/json"}
    data = {
        "user_id": 123,
        "student_name": "Test Student",
        "parent_phone": "+1234567890"
    }
    
    data_bytes = json.dumps(data).encode('utf-8')
    
    try:
        req = urllib.request.Request(url, data=data_bytes, headers=headers, method='POST')
        with urllib.request.urlopen(req) as response:
            result = response.read().decode('utf-8')
            result = json.loads(result)
            
        print("🧪 API Test: Session Creation")
        print(f"   Status Code: {response.status_code}")
        print(f"   Response: {response.text}")
        print(f"   Response JSON: {result}")
        
        if response.status_code == 200:
            print("   ✅ SUCCESS: Session creation working!")
            print(f"   Session ID: {result['data']['session_id']}")
            return True
        else:
            print("   ❌ FAILED: Session creation not working")
            print(f"   Error Detail: {result.get('detail', 'Unknown error')}")
            return False
            
    except Exception as e:
        print(f"   ❌ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = test_session_creation()
    
    if success:
        print("\n🎉 API is working! Test in browser:")
        print("   http://localhost:8000/static/index.html")
        print("   Click 'Start Discovery Test' button")
    else:
        print("\n❌ API not working. Check server logs.")
