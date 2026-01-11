from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.models.database import get_db
from app.schemas.schemas import DocumentUploadResponse, DocumentInfo, DocumentStatusResponse
from app.services.document_service import document_service
from app.services.candidate_service import candidate_service
from app.services.chatbot_service import chatbot_service

router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_MIME_TYPES = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/jpg",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
]

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


async def get_resumeid_from_session(
    authorization: str = Header(...),
    db: AsyncSession = Depends(get_db)
) -> str:
    """Get resumeid from session token"""
    token = authorization[7:] if authorization.startswith("Bearer ") else authorization
    session = await chatbot_service.get_session(db, token)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    return session["resumeid"]


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    doc_type: str,
    file: UploadFile = File(...),
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Upload a document"""
    # Check if candidate is offered
    is_offered = await candidate_service.is_offered_candidate(db, resumeid)
    if not is_offered:
        raise HTTPException(
            status_code=403,
            detail="Document upload is only available for candidates with accepted offers"
        )

    # Validate file type
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Allowed types: PDF, JPEG, PNG, DOC, DOCX"
        )

    # Read file and check size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: 10MB"
        )

    # Reset file position
    await file.seek(0)

    # Upload document
    result = await document_service.upload_document(
        db=db,
        resumeid=resumeid,
        doc_type=doc_type,
        file=file.file,
        filename=file.filename,
        file_size=len(content),
        mime_type=file.content_type
    )

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])

    return DocumentUploadResponse(**result)


@router.get("/list", response_model=List[DocumentInfo])
async def list_documents(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """List all uploaded documents"""
    documents = await document_service.get_candidate_documents(db, resumeid)
    return [DocumentInfo(**doc) for doc in documents]


@router.get("/requirements", response_model=DocumentStatusResponse)
async def get_document_requirements(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Get required documents and their status"""
    # Check if candidate is offered
    is_offered = await candidate_service.is_offered_candidate(db, resumeid)
    if not is_offered:
        raise HTTPException(
            status_code=403,
            detail="Document requirements are only shown for candidates with accepted offers"
        )

    status = await document_service.get_required_documents(db, resumeid)
    return DocumentStatusResponse(**status)


@router.delete("/{document_id}")
async def delete_document(
    document_id: int,
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Delete an uploaded document"""
    result = await document_service.delete_document(db, document_id, resumeid)
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result
