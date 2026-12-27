BEGIN;

-- Shared updated_at trigger function (idempotent).
CREATE OR REPLACE FUNCTION set_updated_at_timestamp()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1) discovery_tests
CREATE TABLE IF NOT EXISTS discovery_tests (
  id BIGSERIAL PRIMARY KEY,
  session_id UUID NOT NULL UNIQUE,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_phone VARCHAR(20),
  status VARCHAR(24) NOT NULL DEFAULT 'in_progress'
    CHECK (status IN ('in_progress', 'completed', 'expired', 'failed')),
  time_limit_seconds INTEGER NOT NULL DEFAULT 120
    CHECK (time_limit_seconds > 0 AND time_limit_seconds <= 3600),
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMPTZ,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CHECK (parent_phone IS NULL OR parent_phone ~ '^\+?[1-9]\d{7,14}$')
);

CREATE INDEX IF NOT EXISTS idx_discovery_tests_user_id ON discovery_tests(user_id);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_status ON discovery_tests(status);
CREATE INDEX IF NOT EXISTS idx_discovery_tests_started_at ON discovery_tests(started_at DESC);

DROP TRIGGER IF EXISTS trg_discovery_tests_updated_at ON discovery_tests;
CREATE TRIGGER trg_discovery_tests_updated_at
BEFORE UPDATE ON discovery_tests
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

-- 2) test_responses
CREATE TABLE IF NOT EXISTS test_responses (
  id BIGSERIAL PRIMARY KEY,
  discovery_test_id BIGINT NOT NULL REFERENCES discovery_tests(id) ON DELETE CASCADE,
  question_number SMALLINT NOT NULL CHECK (question_number BETWEEN 1 AND 5),
  dimension VARCHAR(64) NOT NULL
    CHECK (dimension IN ('logical_reasoning', 'creativity', 'analytical_thinking', 'communication', 'problem_solving')),
  question_id VARCHAR(64) NOT NULL,
  selected_option_id VARCHAR(8) NOT NULL,
  answer_text TEXT,
  score SMALLINT NOT NULL CHECK (score BETWEEN 0 AND 5),
  difficulty VARCHAR(16) NOT NULL CHECK (difficulty IN ('easy', 'advanced')),
  responded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(discovery_test_id, question_number)
);

CREATE INDEX IF NOT EXISTS idx_test_responses_discovery_test_id ON test_responses(discovery_test_id);
CREATE INDEX IF NOT EXISTS idx_test_responses_dimension ON test_responses(dimension);

-- 3) learning_profiles
CREATE TABLE IF NOT EXISTS learning_profiles (
  id BIGSERIAL PRIMARY KEY,
  discovery_test_id BIGINT NOT NULL UNIQUE REFERENCES discovery_tests(id) ON DELETE CASCADE,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  learning_style VARCHAR(64),
  learning_archetype VARCHAR(64) NOT NULL
    CHECK (learning_archetype IN ('Innovator', 'Analytical Explorer', 'Creative Builder', 'Strategic Thinker', 'Systems Solver')),
  strengths JSONB NOT NULL DEFAULT '[]'::jsonb,
  growth_areas JSONB NOT NULL DEFAULT '[]'::jsonb,
  subject_recommendations JSONB NOT NULL DEFAULT '[]'::jsonb,
  aptitude_narrative_summary TEXT NOT NULL,
  confidence_score NUMERIC(4,3) NOT NULL CHECK (confidence_score >= 0.000 AND confidence_score <= 1.000),
  scores JSONB NOT NULL DEFAULT '{}'::jsonb,
  model_source VARCHAR(64) NOT NULL DEFAULT 'deterministic_fallback',
  schema_version INTEGER NOT NULL DEFAULT 1,
  generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_learning_profiles_user_id ON learning_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_learning_profiles_archetype ON learning_profiles(learning_archetype);

DROP TRIGGER IF EXISTS trg_learning_profiles_updated_at ON learning_profiles;
CREATE TRIGGER trg_learning_profiles_updated_at
BEFORE UPDATE ON learning_profiles
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

-- 4) generated_certificates
CREATE TABLE IF NOT EXISTS generated_certificates (
  id BIGSERIAL PRIMARY KEY,
  learning_profile_id BIGINT NOT NULL REFERENCES learning_profiles(id) ON DELETE CASCADE,
  student_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  certificate_type VARCHAR(32) NOT NULL DEFAULT 'learning_dna',
  file_path TEXT NOT NULL,
  public_url TEXT,
  access_level VARCHAR(16) NOT NULL CHECK (access_level IN ('public', 'private')),
  private_token VARCHAR(255) UNIQUE,
  token_expires_at TIMESTAMPTZ,
  storage_provider VARCHAR(32) NOT NULL DEFAULT 'local_static',
  status VARCHAR(24) NOT NULL DEFAULT 'generated'
    CHECK (status IN ('generated', 'delivery_initiated', 'delivered', 'failed', 'revoked')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_generated_certificates_learning_profile_id ON generated_certificates(learning_profile_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_student_id ON generated_certificates(student_id);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_status ON generated_certificates(status);
CREATE INDEX IF NOT EXISTS idx_generated_certificates_created_at ON generated_certificates(created_at DESC);

DROP TRIGGER IF EXISTS trg_generated_certificates_updated_at ON generated_certificates;
CREATE TRIGGER trg_generated_certificates_updated_at
BEFORE UPDATE ON generated_certificates
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

-- 5) delivery_logs
CREATE TABLE IF NOT EXISTS delivery_logs (
  id BIGSERIAL PRIMARY KEY,
  generated_certificate_id BIGINT REFERENCES generated_certificates(id) ON DELETE SET NULL,
  learning_profile_id BIGINT REFERENCES learning_profiles(id) ON DELETE SET NULL,
  channel VARCHAR(24) NOT NULL DEFAULT 'whatsapp',
  provider VARCHAR(32) NOT NULL DEFAULT 'twilio',
  to_number VARCHAR(32) NOT NULL,
  template_name VARCHAR(128),
  delivery_mode VARCHAR(24) NOT NULL CHECK (delivery_mode IN ('media', 'secure_link', 'text')),
  message_sid VARCHAR(255),
  status VARCHAR(32) NOT NULL
    CHECK (status IN ('queued', 'sent', 'delivered', 'read', 'undelivered', 'failed', 'failed_attempt', 'callback_received')),
  error_code VARCHAR(64),
  error_message TEXT,
  attempt_count INTEGER NOT NULL DEFAULT 1,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_delivery_logs_message_sid ON delivery_logs(message_sid);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_status ON delivery_logs(status);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_generated_certificate_id ON delivery_logs(generated_certificate_id);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_learning_profile_id ON delivery_logs(learning_profile_id);
CREATE INDEX IF NOT EXISTS idx_delivery_logs_created_at ON delivery_logs(created_at DESC);

DROP TRIGGER IF EXISTS trg_delivery_logs_updated_at ON delivery_logs;
CREATE TRIGGER trg_delivery_logs_updated_at
BEFORE UPDATE ON delivery_logs
FOR EACH ROW
EXECUTE FUNCTION set_updated_at_timestamp();

COMMIT;
