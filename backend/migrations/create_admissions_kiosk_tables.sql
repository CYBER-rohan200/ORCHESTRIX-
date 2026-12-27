-- Admissions Kiosk Database Schema
-- Creates all required tables for the integrated admissions kiosk system

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Kiosk Sessions Table
-- Stores complete kiosk workflow session state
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
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_workflow_status CHECK (workflow_status IN (
        'initialized', 'test_started', 'test_in_progress', 'test_completed',
        'profile_generated', 'certificate_generated', 'delivery_initiated',
        'delivery_completed', 'failed', 'cancelled'
    ))
);

-- Discovery Tests Table (Enhanced)
-- Stores discovery test sessions with kiosk integration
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
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_discovery_status CHECK (status IN (
        'in_progress', 'completed', 'expired', 'cancelled', 'failed'
    ))
);

-- Test Responses Table (Enhanced)
-- Stores individual test responses with scoring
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
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_difficulty CHECK (difficulty IN ('easy', 'advanced')),
    CONSTRAINT chk_score CHECK (score >= 1 AND score <= 5),
    UNIQUE(discovery_test_id, question_number)
);

-- Learning Profiles Table (Enhanced)
-- Stores AI-generated learning profiles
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
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_archetype CHECK (learning_archetype IN (
        'Innovator', 'Analytical Explorer', 'Creative Builder',
        'Strategic Thinker', 'Systems Solver'
    ))
);

-- Generated Certificates Table
-- Stores certificate metadata and access information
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
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_access_level CHECK (access_level IN ('public', 'private')),
    CONSTRAINT chk_certificate_status CHECK (status IN (
        'generated', 'delivered', 'expired', 'revoked', 'failed'
    ))
);

-- Delivery Logs Table (Enhanced)
-- Comprehensive delivery tracking for all channels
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
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    CONSTRAINT chk_delivery_status CHECK (status IN (
        'queued', 'sent', 'delivered', 'read', 'failed', 'expired', 'cancelled'
    )),
    CONSTRAINT chk_delivery_mode CHECK (delivery_mode IN (
        'text', 'media', 'secure_link', 'public_link', 'email'
    ))
);

-- Legacy Tables (for backward compatibility)

-- Discovery Test Attempts (Legacy)
-- Maintains compatibility with existing discovery test data
CREATE TABLE IF NOT EXISTS discovery_test_attempts (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL,
    user_id INTEGER NOT NULL,
    parent_phone VARCHAR(50),
    answers JSONB NOT NULL DEFAULT '[]',
    scores JSONB NOT NULL DEFAULT '{}',
    learning_style VARCHAR(100),
    strengths TEXT[],
    recommendations TEXT[],
    completed_in_seconds INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Learning DNA Certificates (Legacy)
-- Legacy certificate metadata storage
CREATE TABLE IF NOT EXISTS learning_dna_certificates (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL,
    student_name VARCHAR(255) NOT NULL,
    learning_profile JSONB NOT NULL,
    scores JSONB NOT NULL DEFAULT '{}',
    ai_summary TEXT,
    access_level VARCHAR(20) DEFAULT 'public',
    file_path VARCHAR(500) NOT NULL,
    public_url VARCHAR(1000) NOT NULL,
    private_token VARCHAR(255),
    token_expires_at TIMESTAMP WITH TIME ZONE,
    created_at_epoch INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- WhatsApp Delivery Logs (Legacy)
-- Legacy WhatsApp delivery tracking
CREATE TABLE IF NOT EXISTS whatsapp_delivery_logs (
    id SERIAL PRIMARY KEY,
    message_sid VARCHAR(255),
    status VARCHAR(50) NOT NULL,
    to_number VARCHAR(50) NOT NULL,
    channel VARCHAR(50) DEFAULT 'whatsapp',
    event_type VARCHAR(50) NOT NULL,
    attempt INTEGER DEFAULT 1,
    error_code VARCHAR(100),
    error_message TEXT,
    payload JSONB DEFAULT '{}',
    context JSONB DEFAULT '{}',
    logged_at_epoch INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for Performance Optimization

-- Kiosk Sessions Indexes
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_session_id ON kiosk_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_user_id ON kiosk_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_status ON kiosk_sessions(workflow_status);
CREATE INDEX IF NOT EXISTS idx_kiosk_sessions_created_at ON kiosk_sessions(created_at);

-- Discovery Tests Indexes
CREATE INDEX IF NOT EXISTS idx_discovery_tests_session_id ON discovery_tests(session_id);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_user_id ON discovery_tests(user_id);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_status ON discovery_tests(status);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_created_at ON discovery_tests(created_at);

-- Test Responses Indexes
CREATE INDEX IF NOT EXISTS idx_test_responses_discovery_test_id ON test_responses(discovery_test_id);
CREATE INDEX IF NOT EXISTS idx_test_responses_dimension ON test_responses(dimension);

-- Learning Profiles Indexes
CREATE INDEX IF NOT EXISTS idx_learning_profiles_user_id ON learning_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_learning_profiles_archetype ON learning_profiles(learning_archetype);
CREATE INDEX IF NOT EXISTS idx_learning_profiles_discovery_test_id ON learning_profiles(discovery_test_id);

-- Generated Certificates Indexes
CREATE INDEX IF NOT EXISTS idx_generated_certificates_learning_profile_id ON generated_certificates(learning_profile_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_student_id ON generated_certificates(student_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_private_token ON generated_certificates(private_token);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_status ON generated_certificates(status);

-- Delivery Logs Indexes
CREATE INDEX IF NOT EXISTS idx_delivery_logs_message_sid ON delivery_logs(message_sid);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_to_number ON delivery_logs(to_number);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_status ON delivery_logs(status);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_created_at ON delivery_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_certificate_id ON delivery_logs(generated_certificate_id);

-- Legacy Tables Indexes
CREATE INDEX IF NOT EXISTS idx_discovery_attempts_session_id ON discovery_test_attempts(session_id);
CREATE INDEX IF NOT EXISTS idx_discovery_attempts_user_id ON discovery_test_attempts(user_id);
CREATE INDEX IF NOT EXISTS idx_learning_dna_certificates_student_id ON learning_dna_certificates(student_id);
CREATE INDEX IF NOT EXISTS idx_whatsapp_logs_message_sid ON whatsapp_delivery_logs(message_sid);

-- Triggers for Automatic Timestamp Updates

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

-- Views for Common Queries

-- Kiosk Session Summary View
CREATE OR REPLACE VIEW v_kiosk_session_summary AS
SELECT 
    ks.session_id,
    ks.user_id,
    ks.student_name,
    ks.parent_phone,
    ks.workflow_status,
    ks.created_at,
    ks.updated_at,
    dt.session_id as discovery_session_id,
    lp.learning_archetype,
    gc.file_path as certificate_file,
    gc.access_level as certificate_access,
    dl.status as delivery_status,
    dl.message_sid as delivery_sid,
    CASE 
        WHEN ks.error_log IS NOT NULL AND array_length(ks.error_log, 1) > 0 THEN true
        ELSE false
    END as has_errors
FROM kiosk_sessions ks
LEFT JOIN discovery_tests dt ON ks.discovery_session_id = dt.session_id
LEFT JOIN learning_profiles lp ON dt.id = lp.discovery_test_id
LEFT JOIN generated_certificates gc ON lp.id = gc.learning_profile_id
LEFT JOIN delivery_logs dl ON gc.id = dl.generated_certificate_id
ORDER BY ks.created_at DESC;

-- Delivery Statistics View
CREATE OR REPLACE VIEW v_delivery_statistics AS
SELECT 
    DATE(dl.created_at) as delivery_date,
    dl.provider,
    dl.channel,
    dl.status,
    COUNT(*) as delivery_count,
    COUNT(DISTINCT dl.to_number) as unique_recipients,
    AVG(dl.attempt_count) as avg_attempts
FROM delivery_logs dl
WHERE dl.created_at >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY DATE(dl.created_at), dl.provider, dl.channel, dl.status
ORDER BY delivery_date DESC, delivery_count DESC;

-- Learning Archetype Distribution View
CREATE OR REPLACE VIEW v_learning_archetype_distribution AS
SELECT 
    lp.learning_archetype,
    COUNT(*) as student_count,
    AVG(lp.confidence_score) as avg_confidence,
    COUNT(*) * 100.0 / SUM(COUNT(*)) OVER () as percentage
FROM learning_profiles lp
WHERE lp.created_at >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY lp.learning_archetype
ORDER BY student_count DESC;

-- Sample Data for Testing (Optional)
-- Uncomment to insert sample data for development/testing

-- INSERT INTO kiosk_sessions (session_id, user_id, student_name, parent_phone, workflow_status)
-- VALUES 
--     ('demo-session-1', 1, 'Demo Student 1', '+1234567890', 'delivery_completed'),
--     ('demo-session-2', 2, 'Demo Student 2', '+0987654321', 'certificate_generated')
-- ON CONFLICT (session_id) DO NOTHING;

-- Comments for Documentation

COMMENT ON TABLE kiosk_sessions IS 'Stores complete admissions kiosk workflow session state and progress';
COMMENT ON TABLE discovery_tests IS 'Discovery test sessions with enhanced kiosk integration';
COMMENT ON TABLE test_responses IS 'Individual test responses with dimension-based scoring';
COMMENT ON TABLE learning_profiles IS 'AI-generated learning profiles with archetype classification';
COMMENT ON TABLE generated_certificates IS 'Certificate metadata with access control and expiration';
COMMENT ON TABLE delivery_logs IS 'Comprehensive delivery tracking across all channels';

COMMENT ON COLUMN kiosk_sessions.workflow_status IS 'Current state in the kiosk workflow pipeline';
COMMENT ON COLUMN learning_profiles.learning_archetype IS 'Primary learning style classification';
COMMENT ON COLUMN generated_certificates.private_token IS 'Secure access token for private certificates';
COMMENT ON COLUMN delivery_logs.payload IS 'Full delivery request/response payload for debugging';
