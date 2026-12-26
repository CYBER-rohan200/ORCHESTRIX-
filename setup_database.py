"""
Database Setup Script for Admissions Kiosk System
Creates all required tables using Supabase client
"""

from db import supabase
import traceback

def create_table_if_not_exists(table_name: str, create_sql: str):
    """Create table if it doesn't exist"""
    try:
        # Check if table exists
        result = supabase.table(table_name).select("count").limit(1).execute()
        print(f"✅ Table '{table_name}' already exists")
        return True
    except Exception as e:
        if "does not exist" in str(e) or "relation" in str(e).lower():
            try:
                # Create table using raw SQL
                supabase.rpc('exec_sql', {'sql': create_sql}).execute()
                print(f"✅ Created table '{table_name}'")
                return True
            except Exception as create_error:
                print(f"❌ Failed to create table '{table_name}': {create_error}")
                return False
        else:
            print(f"❌ Error checking table '{table_name}': {e}")
            return False

def setup_database():
    """Setup all required tables"""
    print("🚀 Setting up Admissions Kiosk Database...")
    print("=" * 50)
    
    # Table definitions (simplified for Supabase)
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
            );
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
            );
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
            );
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
            );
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
            );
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
                attempt_count INTEGER DEFAULT 1 CHECK (attempt_count > 0),
                error_code VARCHAR(100),
                error_message TEXT,
                payload JSONB DEFAULT '{}',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            );
        """,
        
        "error_logs": """
            CREATE TABLE IF NOT EXISTS error_logs (
                id SERIAL PRIMARY KEY,
                error_code VARCHAR(100) NOT NULL,
                message TEXT NOT NULL,
                category VARCHAR(50) NOT NULL,
                severity VARCHAR(20) NOT NULL,
                session_id VARCHAR(255),
                user_id INTEGER,
                context JSONB DEFAULT '{}',
                stack_trace TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            );
        """,
        
        "performance_logs": """
            CREATE TABLE IF NOT EXISTS performance_logs (
                id SERIAL PRIMARY KEY,
                operation VARCHAR(100) NOT NULL,
                duration_ms DECIMAL(10,2) NOT NULL,
                success BOOLEAN NOT NULL,
                session_id VARCHAR(255),
                user_id INTEGER,
                context JSONB DEFAULT '{}',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            );
        """
    }
    
    success_count = 0
    total_count = len(tables)
    
    for table_name, create_sql in tables.items():
        try:
            # Try to create table using Supabase SQL editor approach
            # First, let's try a simple insert to see if table exists
            try:
                supabase.table(table_name).select("count").limit(1).execute()
                print(f"✅ Table '{table_name}' already exists")
                success_count += 1
            except:
                # Table doesn't exist, try to create it
                print(f"🔧 Creating table '{table_name}'...")
                
                # For Supabase, we need to use the SQL editor or create via API
                # Let's try using the raw approach
                try:
                    # Create a basic record to trigger table creation
                    if table_name == "kiosk_sessions":
                        supabase.rpc('exec_sql', {
                            'sql': f"""
                                CREATE TABLE IF NOT EXISTS {table_name} (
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
                                    metadata JSONB DEFAULT '{{}}',
                                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                                );
                            """
                        }).execute()
                        success_count += 1
                        print(f"✅ Created table '{table_name}'")
                    
                except Exception as sql_error:
                    print(f"❌ Failed to create table '{table_name}': {sql_error}")
                    print(f"   You may need to create this table manually in Supabase SQL Editor")
                    print(f"   SQL: {create_sql[:100]}...")
                    
        except Exception as e:
            print(f"❌ Error with table '{table_name}': {e}")
            traceback.print_exc()
    
    print("\n" + "=" * 50)
    print(f"📊 Database Setup Summary:")
    print(f"   ✅ Successfully created: {success_count}/{total_count} tables")
    
    if success_count == total_count:
        print("🎉 All tables created successfully!")
    else:
        print("⚠️  Some tables need manual creation in Supabase SQL Editor")
        print("📝 Please copy the SQL from migrations/create_admissions_kiosk_tables.sql")
        print("   and run it in your Supabase SQL Editor")
    
    print("=" * 50)

if __name__ == "__main__":
    setup_database()
