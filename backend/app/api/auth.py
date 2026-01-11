from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
import random
import hashlib
from datetime import datetime, timedelta

from app.models.database import get_db
from app.schemas.schemas import OTPRequest, OTPVerify, AuthResponse
from app.services.candidate_service import candidate_service
from app.services.chatbot_service import chatbot_service
from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


def generate_otp() -> str:
    """Generate 6-digit OTP"""
    return str(random.randint(100000, 999999))


def hash_otp(otp: str) -> str:
    """Hash OTP for storage"""
    return hashlib.sha256(otp.encode()).hexdigest()


@router.post("/request-otp", response_model=AuthResponse)
async def request_otp(
    request: OTPRequest,
    db: AsyncSession = Depends(get_db)
):
    """Request OTP for authentication"""
    if not request.phone and not request.email:
        raise HTTPException(status_code=400, detail="Phone or email required")

    # Find candidate
    candidate = None
    if request.phone:
        candidate = await candidate_service.get_candidate_by_phone(db, request.phone)
    elif request.email:
        candidate = await candidate_service.get_candidate_by_email(db, request.email)

    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Generate and store OTP
    otp = generate_otp()
    otp_hash = hash_otp(otp)
    expiry = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

    # Upsert into candidates_auth
    query = """
        INSERT INTO candidates_auth (resumeid, phone, email, otp_hash, otp_expiry, created_at)
        VALUES (:resumeid, :phone, :email, :otp_hash, :otp_expiry, :now)
        ON CONFLICT (phone) DO UPDATE SET
            otp_hash = :otp_hash,
            otp_expiry = :otp_expiry
    """
    await db.execute(
        text(query),
        {
            "resumeid": candidate["resumeid"],
            "phone": candidate.get("phone"),
            "email": candidate.get("email"),
            "otp_hash": otp_hash,
            "otp_expiry": expiry,
            "now": datetime.utcnow()
        }
    )
    await db.commit()

    # In production, send OTP via SMS/Email
    # For demo, we'll return it (REMOVE IN PRODUCTION)
    print(f"OTP for {request.phone or request.email}: {otp}")

    return AuthResponse(
        success=True,
        message=f"OTP sent to {'phone' if request.phone else 'email'}"
    )


@router.post("/verify-otp", response_model=AuthResponse)
async def verify_otp(
    request: OTPVerify,
    db: AsyncSession = Depends(get_db)
):
    """Verify OTP and create session"""
    if not request.phone and not request.email:
        raise HTTPException(status_code=400, detail="Phone or email required")

    # Get stored OTP
    query = """
        SELECT resumeid, otp_hash, otp_expiry
        FROM candidates_auth
        WHERE phone = :phone OR email = :email
    """
    result = await db.execute(
        text(query),
        {"phone": request.phone, "email": request.email}
    )
    row = result.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="No OTP request found")

    # Verify OTP
    if row.otp_hash != hash_otp(request.otp):
        raise HTTPException(status_code=400, detail="Invalid OTP")

    if row.otp_expiry < datetime.utcnow():
        raise HTTPException(status_code=400, detail="OTP expired")

    # Mark as verified
    update_query = """
        UPDATE candidates_auth
        SET verified = true, last_login = :now, otp_hash = NULL
        WHERE resumeid = :resumeid
    """
    await db.execute(
        text(update_query),
        {"now": datetime.utcnow(), "resumeid": row.resumeid}
    )

    # Create chat session
    session_token = await chatbot_service.create_session(
        db, row.resumeid, "web"
    )

    return AuthResponse(
        success=True,
        message="Authentication successful",
        session_token=session_token,
        resumeid=row.resumeid
    )
