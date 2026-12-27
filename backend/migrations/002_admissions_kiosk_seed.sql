BEGIN;

-- Seed a demo discovery test session for smoke testing and dashboard demos.
WITH seeded_test AS (
  INSERT INTO discovery_tests (
    session_id,
    user_id,
    parent_phone,
    status,
    metadata
  )
  VALUES (
    '00000000-0000-0000-0000-000000000001',
    2,
    '+911234567890',
    'completed',
    '{"seed": true, "source": "migration_002"}'::jsonb
  )
  ON CONFLICT (session_id) DO UPDATE
    SET status = EXCLUDED.status,
        parent_phone = EXCLUDED.parent_phone,
        metadata = EXCLUDED.metadata
  RETURNING id, user_id
),
seeded_profile AS (
  INSERT INTO learning_profiles (
    discovery_test_id,
    user_id,
    learning_style,
    learning_archetype,
    strengths,
    growth_areas,
    subject_recommendations,
    aptitude_narrative_summary,
    confidence_score,
    scores,
    model_source
  )
  SELECT
    st.id,
    st.user_id,
    'analytical-structured',
    'Strategic Thinker',
    '["Planning", "Analytical decomposition"]'::jsonb,
    '["Creative exploration", "Verbal confidence"]'::jsonb,
    '["Economics", "Operations Basics", "Applied Mathematics"]'::jsonb,
    'Seed profile indicates strong structured reasoning with high execution potential.',
    0.830,
    '{"logical_reasoning": 84, "creativity": 61, "analytical_thinking": 88, "communication": 65, "problem_solving": 90}'::jsonb,
    'seed'
  FROM seeded_test st
  ON CONFLICT (discovery_test_id) DO NOTHING
  RETURNING id, user_id
)
INSERT INTO generated_certificates (
  learning_profile_id,
  student_id,
  certificate_type,
  file_path,
  public_url,
  access_level,
  status
)
SELECT
  sp.id,
  sp.user_id,
  'learning_dna',
  'pdfs/learning_dna_certificates/seed_certificate_user2.pdf',
  '/pdfs/learning_dna_certificates/seed_certificate_user2.pdf',
  'public',
  'generated'
FROM seeded_profile sp
ON CONFLICT DO NOTHING;

COMMIT;
