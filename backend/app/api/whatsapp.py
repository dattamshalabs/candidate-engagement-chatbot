from fastapi import APIRouter, Request, Response, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from twilio.twiml.messaging_response import MessagingResponse
from twilio.request_validator import RequestValidator
import re

from app.models.database import get_db
from app.services.candidate_service import candidate_service
from app.services.chatbot_service import chatbot_service
from app.services.document_service import document_service
from app.core.config import settings

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])


def normalize_phone(phone: str) -> str:
    """Normalize phone number (remove whatsapp: prefix and formatting)"""
    # Remove 'whatsapp:' prefix if present
    phone = phone.replace("whatsapp:", "")
    # Remove all non-digit characters except +
    phone = re.sub(r'[^\d+]', '', phone)
    return phone


async def get_or_create_session(
    db: AsyncSession,
    phone: str
) -> tuple[str, str]:
    """Get existing session or create new one for WhatsApp user"""
    normalized_phone = normalize_phone(phone)

    # Find candidate by phone
    candidate = await candidate_service.get_candidate_by_phone(db, normalized_phone)

    if not candidate:
        # Try without country code
        if normalized_phone.startswith('+'):
            phone_without_code = normalized_phone[3:]  # Remove +XX
            candidate = await candidate_service.get_candidate_by_phone(db, phone_without_code)

    if not candidate:
        return None, None

    resumeid = candidate["resumeid"]

    # Check for existing active session
    query = """
        SELECT session_token FROM chat_sessions
        WHERE resumeid = :resumeid AND channel = 'whatsapp' AND is_active = true
        ORDER BY last_activity DESC
        LIMIT 1
    """
    result = await db.execute(text(query), {"resumeid": resumeid})
    row = result.fetchone()

    if row:
        return row.session_token, resumeid

    # Create new session
    session_token = await chatbot_service.create_session(db, resumeid, "whatsapp")
    return session_token, resumeid


@router.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Handle incoming WhatsApp messages from Twilio"""
    # Parse form data
    form_data = await request.form()
    from_number = form_data.get("From", "")
    body = form_data.get("Body", "").strip()
    num_media = int(form_data.get("NumMedia", 0))

    # Validate request (optional but recommended for production)
    # validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)
    # signature = request.headers.get("X-Twilio-Signature", "")
    # url = str(request.url)
    # if not validator.validate(url, dict(form_data), signature):
    #     raise HTTPException(status_code=403, detail="Invalid signature")

    # Create TwiML response
    response = MessagingResponse()

    # Get or create session
    session_token, resumeid = await get_or_create_session(db, from_number)

    if not session_token:
        response.message(
            "Welcome! I couldn't find your profile in our system. "
            "Please make sure you're using the phone number registered with your application. "
            "If you need help, please contact our HR team."
        )
        return Response(
            content=str(response),
            media_type="application/xml"
        )

    # Handle media (document upload)
    if num_media > 0:
        # Check if candidate is offered
        is_offered = await candidate_service.is_offered_candidate(db, resumeid)

        if is_offered:
            media_url = form_data.get("MediaUrl0")
            media_type = form_data.get("MediaContentType0")

            response.message(
                f"I received your document. Please note that for security, "
                f"we recommend uploading documents through our secure web portal. "
                f"Would you like me to send you the link?"
            )
        else:
            response.message(
                "Document upload is available only after you've accepted an offer. "
                "If you have any questions about your application, feel free to ask!"
            )

        return Response(
            content=str(response),
            media_type="application/xml"
        )

    # Handle text message
    if not body:
        response.message(
            "Hi! I'm your candidate assistant. You can ask me about:\n"
            "• Your application status\n"
            "• Interview schedule\n"
            "• Company policies\n"
            "• Job openings\n"
            "• Pre-joining requirements\n\n"
            "How can I help you today?"
        )
        return Response(
            content=str(response),
            media_type="application/xml"
        )

    # Process message through chatbot
    try:
        result = await chatbot_service.process_message(
            db=db,
            session_token=session_token,
            user_message=body
        )

        if "error" in result:
            response.message(
                "I'm having trouble processing your request. "
                "Please try again or contact our HR team for assistance."
            )
        else:
            # Split long messages if needed (WhatsApp has 1600 char limit)
            bot_response = result["response"]
            if len(bot_response) > 1500:
                # Split into multiple messages
                chunks = [bot_response[i:i+1500] for i in range(0, len(bot_response), 1500)]
                for chunk in chunks:
                    response.message(chunk)
            else:
                response.message(bot_response)

    except Exception as e:
        print(f"Error processing WhatsApp message: {e}")
        response.message(
            "Sorry, I encountered an error. Please try again in a moment."
        )

    return Response(
        content=str(response),
        media_type="application/xml"
    )


@router.get("/webhook")
async def verify_webhook(request: Request):
    """Webhook verification for Twilio (if needed)"""
    return {"status": "verified"}


# Quick reply handlers for common intents
QUICK_REPLIES = {
    "status": "What is my current application status?",
    "interview": "Do I have any upcoming interviews?",
    "offer": "What is my offer status?",
    "documents": "What documents do I need to submit?",
    "policy": "Tell me about company policies",
    "help": "What can you help me with?"
}


@router.post("/quick-reply/{action}")
async def handle_quick_reply(
    action: str,
    from_number: str,
    db: AsyncSession = Depends(get_db)
):
    """Handle quick reply buttons (if using WhatsApp Business API)"""
    if action not in QUICK_REPLIES:
        return {"error": "Unknown action"}

    session_token, resumeid = await get_or_create_session(db, from_number)
    if not session_token:
        return {"error": "Candidate not found"}

    result = await chatbot_service.process_message(
        db=db,
        session_token=session_token,
        user_message=QUICK_REPLIES[action]
    )

    return result
