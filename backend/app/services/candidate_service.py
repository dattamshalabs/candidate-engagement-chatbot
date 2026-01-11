from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import datetime


class CandidateService:
    """Service for candidate data operations"""

    async def get_candidate_by_phone(self, db: AsyncSession, phone: str) -> Optional[dict]:
        """Get candidate info by phone number"""
        query = """
            SELECT resumeid, candidateemail, currentstatus, currentstage, phone
            FROM turbohire_applicant_data
            WHERE phone = :phone
            LIMIT 1
        """
        result = await db.execute(text(query), {"phone": phone})
        row = result.fetchone()

        if row:
            return {
                "resumeid": row.resumeid,
                "email": row.candidateemail,
                "status": row.currentstatus,
                "stage": row.currentstage,
                "phone": row.phone
            }
        return None

    async def get_candidate_by_email(self, db: AsyncSession, email: str) -> Optional[dict]:
        """Get candidate info by email"""
        query = """
            SELECT resumeid, candidateemail, currentstatus, currentstage, phone
            FROM turbohire_applicant_data
            WHERE LOWER(candidateemail) = LOWER(:email)
            LIMIT 1
        """
        result = await db.execute(text(query), {"email": email})
        row = result.fetchone()

        if row:
            return {
                "resumeid": row.resumeid,
                "email": row.candidateemail,
                "status": row.currentstatus,
                "stage": row.currentstage,
                "phone": row.phone
            }
        return None

    async def get_candidate_by_resumeid(self, db: AsyncSession, resumeid: str) -> Optional[dict]:
        """Get candidate info by resume ID"""
        query = """
            SELECT resumeid, candidateemail, currentstatus, currentstage, phone
            FROM turbohire_applicant_data
            WHERE resumeid = :resumeid
            LIMIT 1
        """
        result = await db.execute(text(query), {"resumeid": resumeid})
        row = result.fetchone()

        if row:
            return {
                "resumeid": row.resumeid,
                "email": row.candidateemail,
                "status": row.currentstatus,
                "stage": row.currentstage,
                "phone": row.phone
            }
        return None

    async def get_application_status(self, db: AsyncSession, resumeid: str) -> dict:
        """Get comprehensive application status for a candidate"""
        # Get basic info
        candidate = await self.get_candidate_by_resumeid(db, resumeid)
        if not candidate:
            return {"error": "Candidate not found"}

        # Get interview details
        interview_query = """
            SELECT jobid, interviewdate, interviewstatus, feedback
            FROM turbohire_interview_data
            WHERE resumeid = :resumeid
            ORDER BY interviewdate DESC
        """
        interview_result = await db.execute(text(interview_query), {"resumeid": resumeid})
        interviews = interview_result.fetchall()

        # Get offer details
        offer_query = """
            SELECT jobid, offerdate, offerstatus, offeracceptancestatus
            FROM turbohire_offerdata
            WHERE resumeid = :resumeid
            ORDER BY offerdate DESC
        """
        offer_result = await db.execute(text(offer_query), {"resumeid": resumeid})
        offers = offer_result.fetchall()

        return {
            "candidate": candidate,
            "interviews": [
                {
                    "jobid": i.jobid,
                    "date": i.interviewdate.isoformat() if i.interviewdate else None,
                    "status": i.interviewstatus,
                    "feedback": i.feedback
                }
                for i in interviews
            ],
            "offers": [
                {
                    "jobid": o.jobid,
                    "date": o.offerdate.isoformat() if o.offerdate else None,
                    "status": o.offerstatus,
                    "acceptance_status": o.offeracceptancestatus
                }
                for o in offers
            ]
        }

    async def get_interview_status(self, db: AsyncSession, resumeid: str) -> list:
        """Get interview status for a candidate"""
        query = """
            SELECT
                i.jobid,
                j.jobstatus,
                i.interviewdate,
                i.interviewstatus,
                i.feedback
            FROM turbohire_interview_data i
            LEFT JOIN turbohire_jobs_data j ON i.jobid = j.jobid
            WHERE i.resumeid = :resumeid
            ORDER BY i.interviewdate DESC
        """
        result = await db.execute(text(query), {"resumeid": resumeid})
        rows = result.fetchall()

        return [
            {
                "jobid": row.jobid,
                "job_status": row.jobstatus,
                "interview_date": row.interviewdate.isoformat() if row.interviewdate else None,
                "interview_status": row.interviewstatus,
                "feedback": row.feedback
            }
            for row in rows
        ]

    async def get_offer_status(self, db: AsyncSession, resumeid: str) -> list:
        """Get offer status for a candidate"""
        query = """
            SELECT
                o.jobid,
                o.offerdate,
                o.offerstatus,
                o.offeracceptancestatus
            FROM turbohire_offerdata o
            WHERE o.resumeid = :resumeid
            ORDER BY o.offerdate DESC
        """
        result = await db.execute(text(query), {"resumeid": resumeid})
        rows = result.fetchall()

        return [
            {
                "jobid": row.jobid,
                "offer_date": row.offerdate.isoformat() if row.offerdate else None,
                "offer_status": row.offerstatus,
                "acceptance_status": row.offeracceptancestatus
            }
            for row in rows
        ]

    async def is_offered_candidate(self, db: AsyncSession, resumeid: str) -> bool:
        """Check if candidate has an accepted offer (for pre-joining features)"""
        query = """
            SELECT COUNT(*) as cnt
            FROM turbohire_offerdata
            WHERE resumeid = :resumeid
            AND LOWER(offeracceptancestatus) = 'accepted'
        """
        result = await db.execute(text(query), {"resumeid": resumeid})
        row = result.fetchone()
        return row.cnt > 0 if row else False


candidate_service = CandidateService()
