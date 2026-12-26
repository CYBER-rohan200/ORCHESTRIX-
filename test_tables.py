"""
Test if database tables exist
"""

from db import supabase

def test_tables():
    """Test if all required tables exist"""
    required_tables = [
        'kiosk_sessions',
        'discovery_tests', 
        'test_responses',
        'learning_profiles',
        'generated_certificates',
        'delivery_logs'
    ]
    
    print("🔍 Testing database table existence...")
    print("=" * 50)
    
    existing_tables = []
    missing_tables = []
    
    for table in required_tables:
        try:
            result = supabase.table(table).select("count").limit(1).execute()
            existing_tables.append(table)
            print(f"✅ {table} - EXISTS")
        except Exception as e:
            missing_tables.append(table)
            print(f"❌ {table} - MISSING")
    
    print("\n" + "=" * 50)
    print(f"📊 Summary:")
    print(f"   ✅ Existing: {len(existing_tables)}")
    print(f"   ❌ Missing: {len(missing_tables)}")
    
    if missing_tables:
        print(f"\n🔧 Missing tables: {', '.join(missing_tables)}")
        print(f"\n📋 To fix this:")
        print(f"   1. Open SUPABASE_TABLES.sql")
        print(f"   2. Copy all SQL content")
        print(f"   3. Go to your Supabase SQL Editor")
        print(f"   4. Paste and run the SQL")
        print(f"   5. Run this test again")
    else:
        print(f"\n🎉 All tables exist! Kiosk controls should work now!")
    
    print("=" * 50)
    
    return len(missing_tables) == 0

if __name__ == "__main__":
    test_tables()
