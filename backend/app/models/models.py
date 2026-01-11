from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey, JSON, Date
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from datetime import datetime
from app.models.database import Base


# ============================================
# EXISTING TURBOHIRE TABLES (Read-only mapping)
# ============================================

class TurbohireApplicant(Base):
    """Existing table: turbohire_applicant_data"""
    __tablename__ = "turbohire_applicant_data"

    resumeid = Column(String, primary_key=True)
    candidateemail = Column(String, index=True)
    currentstatus = Column(String)
    currentstage = Column(String)
    phone = Column(String, index=True)


class TurbohireJob(Base):
    """Existing table: turbohire_jobs_data"""
    __tablename__ = "turbohire_jobs_data"

    jobid = Column(String, primary_key=True)
    jobstatus = Column(String)


class TurbohireInterview(Base):
    """Existing table: turbohire_interview_data"""
    __tablename__ = "turbohire_interview_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jobid = Column(String)
    resumeid = Column(String, index=True)
    interviewdate = Column(DateTime)
    interviewstatus = Column(String)
    feedback = Column(Text)


class TurbohireOffer(Base):
    """Existing table: turbohire_offerdata"""
    __tablename__ = "turbohire_offerdata"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jobid = Column(String)
    resumeid = Column(String, index=True)
    offerdate = Column(Date)
    offerstatus = Column(String)
    offeracceptancestatus = Column(String)


# ============================================
# NEW TABLES FOR CHATBOT
# ============================================

class CandidateAuth(Base):
    """Authentication and verification for candidates"""
    __tablename__ = "candidates_auth"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resumeid = Column(String, index=True)
    phone = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    otp_hash = Column(String, nullable=True)
    otp_expiry = Column(DateTime, nullable=True)
    verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)


class ChatSession(Base):
    """Chat sessions for candidates"""
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resumeid = Column(String, index=True)
    channel = Column(String)  # 'whatsapp' or 'web'
    session_token = Column(String, unique=True, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    messages = relationship("ChatMessage", back_populates="session")


class ChatMessage(Base):
    """Individual chat messages"""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"))
    role = Column(String)  # 'user', 'assistant', 'system'
    content = Column(Text)
    intent = Column(String, nullable=True)  # 'status_check', 'job_search', 'policy_query', etc.
    timestamp = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="messages")


class DocumentUpload(Base):
    """Documents uploaded by candidates"""
    __tablename__ = "document_uploads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resumeid = Column(String, index=True)
    doc_type = Column(String)  # 'id_proof', 'address_proof', 'education', 'experience', 'other'
    s3_key = Column(String)
    original_filename = Column(String)
    file_size = Column(Integer)
    mime_type = Column(String)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    verified = Column(Boolean, default=False)
    verified_by = Column(String, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class ExitSurvey(Base):
    """Exit survey responses"""
    __tablename__ = "exit_surveys"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resumeid = Column(String, index=True)
    survey_type = Column(String)  # 'offer_decline', 'withdrawal', 'post_joining', etc.
    responses = Column(JSON)  # Store all survey responses as JSON
    submitted_at = Column(DateTime, default=datetime.utcnow)
    channel = Column(String)  # 'whatsapp' or 'web'


class DocumentEmbedding(Base):
    """Vector embeddings for policy documents (RAG)"""
    __tablename__ = "document_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doc_name = Column(String, index=True)  # Original document name
    doc_type = Column(String)  # 'policy', 'benefits', 'onboarding', 'offer_letter'
    chunk_index = Column(Integer)
    chunk_text = Column(Text)
    embedding = Column(Vector(1024))  # Voyage AI embedding dimension
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class JobEmbedding(Base):
    """Vector embeddings for job descriptions (semantic search)"""
    __tablename__ = "job_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jobid = Column(String, index=True)
    title = Column(String)
    description = Column(Text)
    location = Column(String, nullable=True)
    requirements = Column(Text, nullable=True)
    embedding = Column(Vector(1024))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
