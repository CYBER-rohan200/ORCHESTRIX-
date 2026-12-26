"""
Quick Database Setup for Supabase
Creates minimal tables needed for kiosk functionality
"""

from db import supabase

def create_minimal_tables():
    """Create essential tables for immediate testing"""
    print("🚀 Creating minimal database setup...")
    
    # Create kiosk_sessions table
    try:
        # Try to create a test session to see if table exists
        supabase.table("kiosk_sessions").select("count").limit(1).execute()
        print("✅ kiosk_sessions table exists")
    except:
        print("🔧 Creating kiosk_sessions table...")
        # You'll need to create this manually in Supabase SQL Editor
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Kiosk Sessions Table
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
        """)
    
    # Create discovery_tests table
    try:
        supabase.table("discovery_tests").select("count").limit(1).execute()
        print("✅ discovery_tests table exists")
    except:
        print("🔧 Creating discovery_tests table...")
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Discovery Tests Table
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
        """)
    
    # Create test_responses table
    try:
        supabase.table("test_responses").select("count").limit(1).execute()
        print("✅ test_responses table exists")
    except:
        print("🔧 Creating test_responses table...")
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Test Responses Table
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
        """)
    
    # Create learning_profiles table
    try:
        supabase.table("learning_profiles").select("count").limit(1).execute()
        print("✅ learning_profiles table exists")
    except:
        print("🔧 Creating learning_profiles table...")
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Learning Profiles Table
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
        """)
    
    # Create generated_certificates table
    try:
        supabase.table("generated_certificates").select("count").limit(1).execute()
        print("✅ generated_certificates table exists")
    except:
        print("🔧 Creating generated_certificates table...")
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Generated Certificates Table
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
        """)
    
    # Create delivery_logs table
    try:
        supabase.table("delivery_logs").select("count").limit(1).execute()
        print("✅ delivery_logs table exists")
    except:
        print("🔧 Creating delivery_logs table...")
        print("⚠️  Please run this SQL in Supabase SQL Editor:")
        print("""
-- Delivery Logs Table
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
);
        """)
    
    print("\n📋 Database Setup Instructions:")
    print("1. Go to your Supabase project")
    print("2. Click on 'SQL Editor'")
    print("3. Copy and paste the SQL statements above")
    print("4. Run the SQL to create all tables")
    print("5. After creating tables, the kiosk controls will work!")

if __name__ == "__main__":
    create_minimal_tables()
