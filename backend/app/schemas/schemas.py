from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# Auth Schemas
class OTPRequest(BaseModel):
    phone: Optional[str] = None
    email: Optional[EmailStr] = None


class OTPVerify(BaseModel):
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    otp: str


class AuthResponse(BaseModel):
    success: bool
    message: str
    session_token: Optional[str] = None
    resumeid: Optional[str] = None


# Chat Schemas
class ChatMessage(BaseModel):
    message: str


class ChatResponse(BaseModel):
    response: str
    intent: Optional[str] = None
    session_token: str


class ChatHistoryItem(BaseModel):
    role: str
    content: str
    intent: Optional[str]
    timestamp: str


# Status Schemas
class ApplicationStatus(BaseModel):
    resumeid: str
    email: str
    status: str
    stage: str
    phone: Optional[str]


class InterviewStatus(BaseModel):
    jobid: str
    job_status: Optional[str]
    interview_date: Optional[str]
    interview_status: str
    feedback: Optional[str]


class OfferStatus(BaseModel):
    jobid: str
    offer_date: Optional[str]
    offer_status: str
    acceptance_status: str


# Job Schemas
class JobSearchQuery(BaseModel):
    query: str
    limit: int = 5


class JobResult(BaseModel):
    jobid: str
    title: str
    description: Optional[str]
    location: Optional[str]
    requirements: Optional[str]
    similarity: float


# Document Schemas
class DocumentUploadResponse(BaseModel):
    success: bool
    document_id: Optional[int] = None
    message: str


class DocumentInfo(BaseModel):
    id: int
    doc_type: str
    filename: str
    file_size: int
    uploaded_at: str
    verified: bool


class RequiredDocument(BaseModel):
    type: str
    name: str
    required: bool
    uploaded: bool
    verified: bool


class DocumentStatusResponse(BaseModel):
    documents: List[RequiredDocument]
    completion_percentage: float


# Survey Schemas
class SurveyQuestion(BaseModel):
    question_id: str
    question_text: str
    question_type: str  # 'rating', 'text', 'multiple_choice'
    options: Optional[List[str]] = None


class SurveyResponse(BaseModel):
    question_id: str
    answer: str


class SurveySubmission(BaseModel):
    survey_type: str
    responses: List[SurveyResponse]


# WhatsApp Schemas
class WhatsAppWebhook(BaseModel):
    From: str
    Body: str
    MessageSid: Optional[str] = None
