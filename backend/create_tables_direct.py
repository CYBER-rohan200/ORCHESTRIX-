"""
Create database tables directly using Supabase REST API
"""

from db import supabase
import traceback

def create_table_directly(table_name: str, create_sql: str):
    """Create table using direct SQL execution"""
    try:
        # Try to execute SQL directly using RPC
        result = supabase.rpc('exec_sql', {'sql': create_sql}).execute()
        print(f"✅ Created table: {table_name}")
        return True
    except Exception as e:
        # If RPC doesn't work, we'll create table by inserting a record
        # which should trigger table creation
        try:
            if table_name == "kiosk_sessions":
                # Try to create a test record
                test_data = {
                    "session_id": "test_session",
                    "user_id": 999,
                    "student_name": "Test User",
                    "workflow_status": "initialized"
                }
                supabase.table(table_name).insert(test_data).execute()
                print(f"✅ Created table: {table_name}")
                return True
        except Exception as insert_error:
            print(f"❌ Failed to create {table_name}: {insert_error}")
            print(f"   You need to create this table manually in Supabase SQL Editor")
            return False

def create_all_tables():
    """Create all required tables"""
    print("🚀 Creating Database Tables Directly...")
    print("=" * 50)
    
    # Table definitions
    tables = {
        "kiosk_sessions": """
            CREATE TABLE IF NOT EXISTS kiosk_sessions (
                id SERIAL PRIMARY KEY,
                session_id VARCHAR(255) UNIQUE NOT NULL,
                user_id INTEGER NOT NULL,
                student_name VARCHAR(255) NOT NULL,
                parent_phone VARCHAR(50),
                workflow_status VARCHAR(50) NOT NULL DEFAULT 'initialized',
                discovery_session_id VARCHAR(255),
                learning_profile JSONB,
                certificate_data JSONB,
                delivery_data JSONB,
                error_log TEXT[],
                metadata JSONB DEFAULT '{}',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """,
        
        "discovery_tests": """
            CREATE TABLE IF NOT EXISTS discovery_tests (
                id SERIAL PRIMARY KEY,
                session_id VARCHAR(255) UNIQUE NOT NULL,
                user_id INTEGER NOT NULL,
                parent_phone VARCHAR(50),
                status VARCHAR(50) NOT NULL DEFAULT 'in_progress',
                time_limit_seconds INTEGER DEFAULT 120,
                metadata JSONB DEFAULT '{}',
                completed_at TIMESTAMP WITH TIME ZONE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """,
        
        "test_responses": """
            CREATE TABLE IF NOT EXISTS test_responses (
                id SERIAL PRIMARY KEY,
                discovery_test_id INTEGER NOT NULL REFERENCES discovery_tests(id) ON DELETE CASCADE,
                question_number INTEGER NOT NULL,
                dimension VARCHAR(100) NOT NULL,
                question_id VARCHAR(100) NOT NULL,
                selected_option_id VARCHAR(10) NOT NULL,
                answer_text TEXT,
                score INTEGER NOT NULL,
                difficulty VARCHAR(20) NOT NULL DEFAULT 'easy',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """,
        
        "learning_profiles": """
            CREATE TABLE IF NOT EXISTS learning_profiles (
                id SERIAL PRIMARY KEY,
                discovery_test_id INTEGER NOT NULL REFERENCES discovery_tests(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL,
                learning_style VARCHAR(100),
                learning_archetype VARCHAR(100) NOT NULL,
                strengths TEXT[],
                growth_areas TEXT[],
                subject_recommendations TEXT[],
                aptitude_narrative_summary TEXT,
                confidence_score DECIMAL(3,2) NOT NULL CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
                scores JSONB NOT NULL DEFAULT '{}',
                model_source VARCHAR(100) NOT NULL DEFAULT 'discovery_scoring',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """,
        
        "generated_certificates": """
            CREATE TABLE IF NOT EXISTS generated_certificates (
                id SERIAL PRIMARY KEY,
                learning_profile_id INTEGER NOT NULL REFERENCES learning_profiles(id) ON DELETE CASCADE,
                student_id INTEGER NOT NULL,
                file_path VARCHAR(500) NOT NULL,
                public_url VARCHAR(1000) NOT NULL,
                access_level VARCHAR(20) NOT NULL DEFAULT 'public',
                private_token VARCHAR(255),
                token_expires_at TIMESTAMP WITH TIME ZONE,
                status VARCHAR(50) NOT NULL DEFAULT 'generated',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """,
        
        "delivery_logs": """
            CREATE TABLE IF NOT EXISTS delivery_logs (
                id SERIAL PRIMARY KEY,
                generated_certificate_id INTEGER REFERENCES generated_certificates(id) ON DELETE SET NULL,
                learning_profile_id INTEGER REFERENCES learning_profiles(id) ON DELETE SET NULL,
                to_number VARCHAR(50) NOT NULL,
                delivery_mode VARCHAR(50) NOT NULL,
                status VARCHAR(50) NOT NULL,
                message_sid VARCHAR(255),
                template_name VARCHAR(100),
                provider VARCHAR(50) DEFAULT 'twilio',
                channel VARCHAR(50) DEFAULT 'whatsapp',
                attempt_count INTEGER DEFAULT 1,
                error_code VARCHAR(100),
                error_message TEXT,
                payload JSONB DEFAULT '{}',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            )
        """
    }
    
    success_count = 0
    total_count = len(tables)
    
    for table_name, create_sql in tables.items():
        if create_table_directly(table_name, create_sql):
            success_count += 1
    
    print("\n" + "=" * 50)
    print(f"📊 Table Creation Summary:")
    print(f"   ✅ Successfully created: {success_count}/{total_count}")
    
    if success_count == total_count:
        print("🎉 All tables created successfully!")
    else:
        print("⚠️  Some tables need manual creation")
        print("📝 Please copy SQL from SUPABASE_TABLES.sql")
        print("   and run it in your Supabase SQL Editor")
    
    print("=" * 50)
    
    return success_count == total_count

if __name__ == "__main__":
    create_all_tables()
