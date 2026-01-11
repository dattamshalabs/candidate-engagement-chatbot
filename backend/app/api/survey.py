from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import List
from datetime import datetime

from app.models.database import get_db
from app.schemas.schemas import SurveyQuestion, SurveySubmission
from app.services.chatbot_service import chatbot_service

router = APIRouter(prefix="/survey", tags=["Survey"])

# Predefined survey templates
SURVEY_TEMPLATES = {
    "candidate_experience": {
        "title": "Candidate Experience Survey",
        "description": "Help us improve our hiring process",
        "questions": [
            {
                "question_id": "overall_rating",
                "question_text": "How would you rate your overall experience with our hiring process?",
                "question_type": "rating",
                "options": ["1", "2", "3", "4", "5"]
            },
            {
                "question_id": "communication",
                "question_text": "How satisfied were you with the communication during the process?",
                "question_type": "rating",
                "options": ["1", "2", "3", "4", "5"]
            },
            {
                "question_id": "interview_experience",
                "question_text": "How was your interview experience?",
                "question_type": "multiple_choice",
                "options": ["Excellent", "Good", "Average", "Poor"]
            },
            {
                "question_id": "suggestions",
                "question_text": "Any suggestions for improvement?",
                "question_type": "text",
                "options": None
            }
        ]
    },
    "offer_decline": {
        "title": "Offer Decline Feedback",
        "description": "Help us understand your decision",
        "questions": [
            {
                "question_id": "decline_reason",
                "question_text": "What was the primary reason for declining the offer?",
                "question_type": "multiple_choice",
                "options": ["Compensation", "Role not a fit", "Another offer", "Location", "Personal reasons", "Other"]
            },
            {
                "question_id": "compensation_feedback",
                "question_text": "If compensation was a factor, how did our offer compare?",
                "question_type": "multiple_choice",
                "options": ["Much lower than expected", "Slightly lower", "Competitive but other factors", "N/A"]
            },
            {
                "question_id": "would_reconsider",
                "question_text": "Would you consider opportunities with us in the future?",
                "question_type": "multiple_choice",
                "options": ["Yes, definitely", "Maybe", "No"]
            },
            {
                "question_id": "additional_feedback",
                "question_text": "Any additional feedback you'd like to share?",
                "question_type": "text",
                "options": None
            }
        ]
    },
    "post_joining": {
        "title": "Post-Joining Feedback",
        "description": "Share your onboarding experience",
        "questions": [
            {
                "question_id": "onboarding_rating",
                "question_text": "How would you rate your onboarding experience?",
                "question_type": "rating",
                "options": ["1", "2", "3", "4", "5"]
            },
            {
                "question_id": "expectations_met",
                "question_text": "Did the role meet your expectations based on the interview process?",
                "question_type": "multiple_choice",
                "options": ["Exceeded expectations", "Met expectations", "Below expectations"]
            },
            {
                "question_id": "team_integration",
                "question_text": "How smoothly were you integrated into your team?",
                "question_type": "rating",
                "options": ["1", "2", "3", "4", "5"]
            },
            {
                "question_id": "improvements",
                "question_text": "What could we improve in the onboarding process?",
                "question_type": "text",
                "options": None
            }
        ]
    }
}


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


@router.get("/types")
async def get_survey_types():
    """Get available survey types"""
    return [
        {
            "type": key,
            "title": value["title"],
            "description": value["description"]
        }
        for key, value in SURVEY_TEMPLATES.items()
    ]


@router.get("/{survey_type}", response_model=List[SurveyQuestion])
async def get_survey_questions(survey_type: str):
    """Get questions for a specific survey"""
    if survey_type not in SURVEY_TEMPLATES:
        raise HTTPException(status_code=404, detail="Survey type not found")

    template = SURVEY_TEMPLATES[survey_type]
    return [SurveyQuestion(**q) for q in template["questions"]]


@router.post("/{survey_type}/submit")
async def submit_survey(
    survey_type: str,
    submission: SurveySubmission,
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Submit survey responses"""
    if survey_type not in SURVEY_TEMPLATES:
        raise HTTPException(status_code=404, detail="Survey type not found")

    # Check if already submitted
    check_query = """
        SELECT id FROM exit_surveys
        WHERE resumeid = :resumeid AND survey_type = :survey_type
    """
    existing = await db.execute(
        text(check_query),
        {"resumeid": resumeid, "survey_type": survey_type}
    )
    if existing.fetchone():
        raise HTTPException(status_code=400, detail="Survey already submitted")

    # Convert responses to dict
    responses_dict = {r.question_id: r.answer for r in submission.responses}

    # Save survey
    insert_query = """
        INSERT INTO exit_surveys (resumeid, survey_type, responses, submitted_at, channel)
        VALUES (:resumeid, :survey_type, :responses, :submitted_at, 'web')
        RETURNING id
    """
    result = await db.execute(
        text(insert_query),
        {
            "resumeid": resumeid,
            "survey_type": survey_type,
            "responses": str(responses_dict),  # JSON string
            "submitted_at": datetime.utcnow()
        }
    )
    await db.commit()
    survey_id = result.fetchone()[0]

    return {
        "success": True,
        "message": "Survey submitted successfully",
        "survey_id": survey_id
    }


@router.get("/{survey_type}/status")
async def get_survey_status(
    survey_type: str,
    resumeid: str = Depends(get_resumeid_from_session),
    db: AsyncSession = Depends(get_db)
):
    """Check if a survey has been submitted"""
    query = """
        SELECT id, submitted_at FROM exit_surveys
        WHERE resumeid = :resumeid AND survey_type = :survey_type
    """
    result = await db.execute(
        text(query),
        {"resumeid": resumeid, "survey_type": survey_type}
    )
    row = result.fetchone()

    if row:
        return {
            "submitted": True,
            "submitted_at": row.submitted_at.isoformat()
        }
    return {"submitted": False}
