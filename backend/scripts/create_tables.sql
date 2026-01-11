-- ============================================
-- Candidate Engagement Chatbot - Database Migration
-- ============================================
-- Run this script to create all necessary tables
-- Prerequisites: PostgreSQL with pgvector extension

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================
-- AUTHENTICATION & SESSIONS
-- ============================================

-- Candidates authentication table
CREATE TABLE IF NOT EXISTS candidates_auth (
    id SERIAL PRIMARY KEY,
    resumeid VARCHAR(255) NOT NULL,
    phone VARCHAR(50) UNIQUE,
    email VARCHAR(255) UNIQUE,
    otp_hash VARCHAR(255),
    otp_expiry TIMESTAMP,
    verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_candidates_auth_resumeid ON candidates_auth(resumeid);
CREATE INDEX IF NOT EXISTS idx_candidates_auth_phone ON candidates_auth(phone);
CREATE INDEX IF NOT EXISTS idx_candidates_auth_email ON candidates_auth(email);

-- Chat sessions table
CREATE TABLE IF NOT EXISTS chat_sessions (
    id SERIAL PRIMARY KEY,
    resumeid VARCHAR(255) NOT NULL,
    channel VARCHAR(50) NOT NULL, -- 'whatsapp' or 'web'
    session_token VARCHAR(255) UNIQUE NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_resumeid ON chat_sessions(resumeid);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_token ON chat_sessions(session_token);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_active ON chat_sessions(is_active);

-- Chat messages table
CREATE TABLE IF NOT EXISTS chat_messages (
    id SERIAL PRIMARY KEY,
    session_id INTEGER REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL, -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    intent VARCHAR(100), -- 'status_check', 'job_search', 'policy_query', etc.
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_timestamp ON chat_messages(timestamp);

-- ============================================
-- DOCUMENT MANAGEMENT
-- ============================================

-- Document uploads table (for candidate documents)
CREATE TABLE IF NOT EXISTS document_uploads (
    id SERIAL PRIMARY KEY,
    resumeid VARCHAR(255) NOT NULL,
    doc_type VARCHAR(100) NOT NULL, -- 'id_proof', 'address_proof', 'education', etc.
    s3_key VARCHAR(500) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_size INTEGER,
    mime_type VARCHAR(100),
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    verified BOOLEAN DEFAULT FALSE,
    verified_by VARCHAR(255),
    verified_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_document_uploads_resumeid ON document_uploads(resumeid);
CREATE INDEX IF NOT EXISTS idx_document_uploads_type ON document_uploads(doc_type);

-- ============================================
-- SURVEYS
-- ============================================

-- Exit surveys table
CREATE TABLE IF NOT EXISTS exit_surveys (
    id SERIAL PRIMARY KEY,
    resumeid VARCHAR(255) NOT NULL,
    survey_type VARCHAR(100) NOT NULL, -- 'candidate_experience', 'offer_decline', 'post_joining'
    responses JSONB NOT NULL,
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    channel VARCHAR(50) -- 'whatsapp' or 'web'
);

CREATE INDEX IF NOT EXISTS idx_exit_surveys_resumeid ON exit_surveys(resumeid);
CREATE INDEX IF NOT EXISTS idx_exit_surveys_type ON exit_surveys(survey_type);

-- ============================================
-- RAG VECTOR EMBEDDINGS
-- ============================================

-- Document embeddings for policy/benefits documents
CREATE TABLE IF NOT EXISTS document_embeddings (
    id SERIAL PRIMARY KEY,
    doc_name VARCHAR(255) NOT NULL,
    doc_type VARCHAR(100) NOT NULL, -- 'policy', 'benefits', 'onboarding', 'offer_letter'
    chunk_index INTEGER NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding vector(1024), -- Voyage AI embedding dimension
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_document_embeddings_doc ON document_embeddings(doc_name);
CREATE INDEX IF NOT EXISTS idx_document_embeddings_type ON document_embeddings(doc_type);

-- Create HNSW index for fast similarity search
CREATE INDEX IF NOT EXISTS idx_document_embeddings_vector
ON document_embeddings USING hnsw (embedding vector_cosine_ops);

-- Job embeddings for semantic job search
CREATE TABLE IF NOT EXISTS job_embeddings (
    id SERIAL PRIMARY KEY,
    jobid VARCHAR(255) UNIQUE NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    location VARCHAR(255),
    requirements TEXT,
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_job_embeddings_jobid ON job_embeddings(jobid);

-- Create HNSW index for job search
CREATE INDEX IF NOT EXISTS idx_job_embeddings_vector
ON job_embeddings USING hnsw (embedding vector_cosine_ops);

-- ============================================
-- HELPER FUNCTIONS
-- ============================================

-- Function to update last_activity timestamp
CREATE OR REPLACE FUNCTION update_last_activity()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE chat_sessions
    SET last_activity = CURRENT_TIMESTAMP
    WHERE id = NEW.session_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update last_activity on new message
DROP TRIGGER IF EXISTS trigger_update_last_activity ON chat_messages;
CREATE TRIGGER trigger_update_last_activity
AFTER INSERT ON chat_messages
FOR EACH ROW
EXECUTE FUNCTION update_last_activity();

-- ============================================
-- GRANT PERMISSIONS (adjust as needed)
-- ============================================

-- Example: GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO your_app_user;

-- ============================================
-- VERIFICATION QUERIES
-- ============================================

-- Check all tables created
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public'
AND table_name IN (
    'candidates_auth',
    'chat_sessions',
    'chat_messages',
    'document_uploads',
    'exit_surveys',
    'document_embeddings',
    'job_embeddings'
);

-- Check pgvector extension
SELECT * FROM pg_extension WHERE extname = 'vector';
