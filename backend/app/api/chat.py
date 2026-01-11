from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.models.database import get_db
from app.schemas.schemas import ChatMessage, ChatResponse, ChatHistoryItem
from app.services.chatbot_service import chatbot_service

router = APIRouter(prefix="/chat", tags=["Chat"])


async def get_session_token(
    authorization: str = Header(..., description="Session token")
) -> str:
    """Extract session token from header"""
    if authorization.startswith("Bearer "):
        return authorization[7:]
    return authorization


@router.post("/message", response_model=ChatResponse)
async def send_message(
    message: ChatMessage,
    session_token: str = Depends(get_session_token),
    db: AsyncSession = Depends(get_db)
):
    """Send a message to the chatbot"""
    result = await chatbot_service.process_message(
        db=db,
        session_token=session_token,
        user_message=message.message
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return ChatResponse(
        response=result["response"],
        intent=result.get("intent"),
        session_token=result["session_token"]
    )


@router.get("/history", response_model=List[ChatHistoryItem])
async def get_chat_history(
    session_token: str = Depends(get_session_token),
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    """Get chat history for current session"""
    session = await chatbot_service.get_session(db, session_token)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    history = await chatbot_service.get_chat_history(db, session["id"], limit)
    return [ChatHistoryItem(**msg) for msg in history]


@router.post("/end-session")
async def end_session(
    session_token: str = Depends(get_session_token),
    db: AsyncSession = Depends(get_db)
):
    """End current chat session"""
    from sqlalchemy import text

    query = """
        UPDATE chat_sessions
        SET is_active = false
        WHERE session_token = :token
    """
    await db.execute(text(query), {"token": session_token})
    await db.commit()

    return {"message": "Session ended successfully"}
