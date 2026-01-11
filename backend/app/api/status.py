from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.models.database import get_db
from app.schemas.schemas import ApplicationStatus, InterviewStatus, OfferStatus
from app.services.candidate_service import candidate_service
from app.services.chatbot_service import chatbot_service

router = APIRouter(prefix="/status", tags=["Status"])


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


@router.get("/application", response_model=ApplicationStatus)
async def get_application_status(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Get current application status"""
    candidate = await candidate_service.get_candidate_by_resumeid(db, resumeid)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    return ApplicationStatus(
        resumeid=candidate["resumeid"],
        email=candidate["email"],
        status=candidate["status"],
        stage=candidate["stage"],
        phone=candidate.get("phone")
    )


@router.get("/interviews", response_model=List[InterviewStatus])
async def get_interview_status(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Get all interviews for the candidate"""
    interviews = await candidate_service.get_interview_status(db, resumeid)
    return [InterviewStatus(**i) for i in interviews]


@router.get("/offers", response_model=List[OfferStatus])
async def get_offer_status(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Get all offers for the candidate"""
    offers = await candidate_service.get_offer_status(db, resumeid)
    return [OfferStatus(**o) for o in offers]


@router.get("/summary")
async def get_status_summary(
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Get comprehensive status summary"""
    status = await candidate_service.get_application_status(db, resumeid)
    if "error" in status:
        raise HTTPException(status_code=404, detail=status["error"])
    return status
