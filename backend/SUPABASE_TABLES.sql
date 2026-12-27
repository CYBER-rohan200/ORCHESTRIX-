-- ==========================================
-- ADMISSSIONS KIOSK TABLES FOR SUPABASE
-- ==========================================
-- Run this in your Supabase SQL Editor
-- ==========================================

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

-- Error Logs Table (for debugging)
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

-- Performance Logs Table (for monitoring)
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

-- ==========================================
-- ADVANCED FEATURES TABLES
-- ==========================================

-- Student Gamification Profiles
CREATE TABLE IF NOT EXISTS student_gamification (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL UNIQUE,
    total_xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    current_archetype VARCHAR(100) NOT NULL DEFAULT 'balanced-adaptive',
    archetype_tier VARCHAR(50) NOT NULL DEFAULT 'base',
    evolution_history JSONB DEFAULT '[]',
    achievements TEXT[] DEFAULT '{}',
    streaks JSONB DEFAULT '{}',
    last_activity TIMESTAMP WITH TIME ZONE,
    stats JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Predictive Analytics Risk Scores
CREATE TABLE IF NOT EXISTS risk_predictions (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL,
    risk_level VARCHAR(20) NOT NULL,
    dropout_probability DECIMAL(5,4),
    struggle_probability DECIMAL(5,4),
    key_risk_factors TEXT[],
    recommended_interventions TEXT[],
    confidence DECIMAL(5,4),
    prediction_horizon_days INTEGER DEFAULT 14,
    features JSONB DEFAULT '{}',
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Curriculum RAG Documents
CREATE TABLE IF NOT EXISTS curriculum_documents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    subject VARCHAR(100),
    grade_level INTEGER,
    content_hash VARCHAR(64),
    file_path VARCHAR(500),
    metadata JSONB DEFAULT '{}',
    chunks_count INTEGER DEFAULT 0,
    indexed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Communication Threads
CREATE TABLE IF NOT EXISTS communication_threads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    thread_type VARCHAR(50) NOT NULL,
    student_id INTEGER NOT NULL,
    participants JSONB NOT NULL DEFAULT '[]',
    last_message_at TIMESTAMP WITH TIME ZONE,
    last_message_preview TEXT,
    metadata JSONB DEFAULT '{}',
    archived BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Communication Messages
CREATE TABLE IF NOT EXISTS communication_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id UUID NOT NULL REFERENCES communication_threads(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL,
    sender_role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    message_type VARCHAR(20) NOT NULL DEFAULT 'text',
    media_url VARCHAR(1000),
    translations JSONB DEFAULT '{}',
    reply_to UUID REFERENCES communication_messages(id),
    metadata JSONB DEFAULT '{}',
    read_by INTEGER[] DEFAULT '{}',
    deleted BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Learning Paths
CREATE TABLE IF NOT EXISTS learning_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id INTEGER NOT NULL,
    goal TEXT NOT NULL,
    goal_node_id VARCHAR(255) NOT NULL,
    nodes JSONB NOT NULL DEFAULT '[]',
    total_estimated_hours DECIMAL(6,2) DEFAULT 0,
    weekly_plan JSONB DEFAULT '[]',
    milestones JSONB DEFAULT '[]',
    status VARCHAR(20) DEFAULT 'active',
    progress DECIMAL(5,4) DEFAULT 0,
    current_node_index INTEGER DEFAULT 0,
    adapted_for_archetype VARCHAR(100),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Voice Messages
CREATE TABLE IF NOT EXISTS voice_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    from_number VARCHAR(50) NOT NULL,
    user_id INTEGER NOT NULL,
    audio_url VARCHAR(1000) NOT NULL,
    duration_seconds DECIMAL(6,2),
    transcription TEXT,
    language VARCHAR(10) DEFAULT 'en',
    processed BOOLEAN DEFAULT FALSE,
    response_text TEXT,
    response_audio_url VARCHAR(1000),
    message_sid VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- AR DNA Scenes
CREATE TABLE IF NOT EXISTS ar_dna_scenes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id INTEGER NOT NULL,
    student_name VARCHAR(255) NOT NULL,
    archetype VARCHAR(100) NOT NULL,
    scores JSONB NOT NULL DEFAULT '{}',
    strengths TEXT[] DEFAULT '{}',
    growth_areas TEXT[] DEFAULT '{}',
    confidence_score DECIMAL(3,2),
    scene_data JSONB NOT NULL,
    qr_code_data VARCHAR(1000),
    expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- WhatsApp Delivery Logs (enhanced)
CREATE TABLE IF NOT EXISTS whatsapp_delivery_logs (
    id SERIAL PRIMARY KEY,
    message_sid VARCHAR(255),
    status VARCHAR(50),
    attempt INTEGER DEFAULT 1,
    to_number VARCHAR(50),
    channel VARCHAR(50) DEFAULT 'whatsapp',
    event_type VARCHAR(50),
    error_code VARCHAR(100),
    error_message TEXT,
    context JSONB DEFAULT '{}',
    logged_at_epoch BIGINT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ==========================================
-- INDEXES FOR PERFORMANCE
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_session_id ON kiosk_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_user_id ON kiosk_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_status ON kiosk_sessions(workflow_status);

CREATE INDEX IF NOT EXISTS idx_discovery_tests_session_id ON discovery_tests(session_id);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_user_id ON discovery_tests(user_id);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_status ON discovery_tests(status);

CREATE INDEX IF NOT EXISTS idx_test_responses_discovery_test_id ON test_responses(discovery_test_id);
CREATE INDEX IF NOT EXISTS idx_test_responses_dimension ON test_responses(dimension);

CREATE INDEX IF NOT EXISTS idx_learning_profiles_user_id ON learning_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_learning_profiles_archetype ON learning_profiles(learning_archetype);
CREATE INDEX IF NOT EXISTS idx_learning_profiles_discovery_test_id ON learning_profiles(discovery_test_id);

CREATE INDEX IF NOT EXISTS idx_generated_certificates_learning_profile_id ON generated_certificates(learning_profile_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_student_id ON generated_certificates(student_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_private_token ON generated_certificates(private_token);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_status ON generated_certificates(status);

CREATE INDEX IF NOT EXISTS idx_delivery_logs_message_sid ON delivery_logs(message_sid);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_to_number ON delivery_logs(to_number);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_status ON delivery_logs(status);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_created_at ON delivery_logs(created_at);

-- New indexes
CREATE INDEX IF NOT EXISTS idx_student_gamification_student_id ON student_gamification(student_id);
CREATE INDEX IF NOT EXISTS idx_risk_predictions_student_id ON risk_predictions(student_id);
CREATE INDEX IF NOT EXISTS idx_risk_predictions_risk_level ON risk_predictions(risk_level);
CREATE INDEX IF NOT EXISTS idx_risk_predictions_generated_at ON risk_predictions(generated_at);

CREATE INDEX IF NOT EXISTS idx_curriculum_documents_subject ON curriculum_documents(subject);
CREATE INDEX IF NOT EXISTS idx_curriculum_documents_grade ON curriculum_documents(grade_level);

CREATE INDEX IF NOT EXISTS idx_communication_threads_student_id ON communication_threads(student_id);
CREATE INDEX IF NOT EXISTS idx_communication_threads_archived ON communication_threads(archived);
CREATE INDEX IF NOT EXISTS idx_communication_messages_thread_id ON communication_messages(thread_id);
CREATE INDEX IF NOT EXISTS idx_communication_messages_sender_id ON communication_messages(sender_id);
CREATE INDEX IF NOT EXISTS idx_communication_messages_created_at ON communication_messages(created_at);

CREATE INDEX IF NOT EXISTS idx_learning_paths_student_id ON learning_paths(student_id);
CREATE INDEX IF NOT EXISTS idx_learning_paths_status ON learning_paths(status);

CREATE INDEX IF NOT EXISTS idx_voice_messages_user_id ON voice_messages(user_id);
CREATE INDEX IF NOT EXISTS idx_voice_messages_from_number ON voice_messages(from_number);
CREATE INDEX IF NOT EXISTS idx_voice_messages_message_sid ON voice_messages(message_sid);

CREATE INDEX IF NOT EXISTS idx_ar_dna_scenes_student_id ON ar_dna_scenes(student_id);
CREATE INDEX IF NOT EXISTS idx_ar_dna_scenes_expires_at ON ar_dna_scenes(expires_at);

CREATE INDEX IF NOT EXISTS idx_whatsapp_delivery_logs_message_sid ON whatsapp_delivery_logs(message_sid);
CREATE INDEX IF NOT EXISTS idx_whatsapp_delivery_logs_status ON whatsapp_delivery_logs(status);

-- ==========================================
-- TRIGGERS FOR UPDATED_AT COLUMNS
-- ==========================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at columns
CREATE TRIGGER update_kiosk_sessions_updated_at BEFORE UPDATE ON kiosk_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_discovery_tests_updated_at BEFORE UPDATE ON discovery_tests
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_learning_profiles_updated_at BEFORE UPDATE ON learning_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_generated_certificates_updated_at BEFORE UPDATE ON generated_certificates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_delivery_logs_updated_at BEFORE UPDATE ON delivery_logs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_student_gamification_updated_at BEFORE UPDATE ON student_gamification
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_communication_threads_updated_at BEFORE UPDATE ON communication_threads
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_learning_paths_updated_at BEFORE UPDATE ON learning_paths
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ==========================================
-- ENABLE UUID EXTENSION (required for UUID columns)
-- ==========================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ==========================================
-- DONE!
-- ==========================================
