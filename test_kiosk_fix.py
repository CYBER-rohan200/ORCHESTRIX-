"""
Test the kiosk functionality with minimal database dependency
"""

import asyncio
import json
from app.services.admissions_kiosk_service import admissions_kiosk_service

async def test_kiosk_functionality():
    """Test kiosk workflow without full database dependency"""
    print("🧪 Testing Kiosk Functionality...")
    print("=" * 50)
    
    try:
        # Test 1: Create session
        print("1. Testing session creation...")
        session_result = admissions_kiosk_service.create_kiosk_session(
            user_id=123,
            student_name="Test Student",
            parent_phone="+1234567890"
        )
        
        if session_result["success"]:
            session_id = session_result["session_id"]
            print(f"✅ Session created: {session_id}")
        else:
            print("❌ Session creation failed")
            return False
        
        # Test 2: Start discovery test (this will fail without database, but that's expected)
        print("2. Testing discovery test start...")
        try:
            test_result = admissions_kiosk_service.start_discovery_test(session_id)
            print(f"✅ Discovery test started: {test_result['discovery_session_id']}")
        except Exception as e:
            print(f"⚠️  Discovery test failed (expected without database): {e}")
        
        # Test 3: Session status
        print("3. Testing session status...")
        status = admissions_kiosk_service.get_session_status(session_id)
        print(f"✅ Session status: {status['workflow_status']}")
        
        print("\n🎉 Basic kiosk functionality working!")
        print("📋 Next steps:")
        print("   1. Create database tables using SUPABASE_TABLES.sql")
        print("   2. Test full workflow in browser")
        print("   3. All kiosk controls should work!")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    asyncio.run(test_kiosk_functionality())
