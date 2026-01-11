from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from datetime import datetime
import uuid

from app.services.rag_service import rag_service
from app.services.candidate_service import candidate_service
from app.services.document_service import document_service


class ChatbotService:
    """Main chatbot service that orchestrates all interactions"""

    async def create_session(
        self,
        db: AsyncSession,
        resumeid: str,
        channel: str
    ) -> str:
        """Create a new chat session"""
        session_token = str(uuid.uuid4())

        query = """
            INSERT INTO chat_sessions (resumeid, channel, session_token, started_at, last_activity)
            VALUES (:resumeid, :channel, :session_token, :now, :now)
            RETURNING id
        """
        await db.execute(
            text(query),
            {
                "resumeid": resumeid,
                "channel": channel,
                "session_token": session_token,
                "now": datetime.utcnow()
            }
        )
        await db.commit()
        return session_token

    async def get_session(
        self,
        db: AsyncSession,
        session_token: str
    ) -> Optional[dict]:
        """Get session details"""
        query = """
            SELECT id, resumeid, channel, started_at, last_activity, is_active
            FROM chat_sessions
            WHERE session_token = :token AND is_active = true
        """
        result = await db.execute(text(query), {"token": session_token})
        row = result.fetchone()

        if row:
            return {
                "id": row.id,
                "resumeid": row.resumeid,
                "channel": row.channel,
                "started_at": row.started_at,
                "last_activity": row.last_activity
            }
        return None

    async def get_chat_history(
        self,
        db: AsyncSession,
        session_id: int,
        limit: int = 20
    ) -> List[dict]:
        """Get chat history for a session"""
        query = """
            SELECT role, content, intent, timestamp
            FROM chat_messages
            WHERE session_id = :session_id
            ORDER BY timestamp DESC
            LIMIT :limit
        """
        result = await db.execute(
            text(query),
            {"session_id": session_id, "limit": limit}
        )
        rows = result.fetchall()

        # Reverse to get chronological order
        return [
            {
                "role": row.role,
                "content": row.content,
                "intent": row.intent,
                "timestamp": row.timestamp.isoformat()
            }
            for row in reversed(rows)
        ]

    async def save_message(
        self,
        db: AsyncSession,
        session_id: int,
        role: str,
        content: str,
        intent: Optional[str] = None
    ):
        """Save a chat message"""
        query = """
            INSERT INTO chat_messages (session_id, role, content, intent, timestamp)
            VALUES (:session_id, :role, :content, :intent, :timestamp)
        """
        await db.execute(
            text(query),
            {
                "session_id": session_id,
                "role": role,
                "content": content,
                "intent": intent,
                "timestamp": datetime.utcnow()
            }
        )

        # Update session last activity
        update_query = """
            UPDATE chat_sessions SET last_activity = :now WHERE id = :session_id
        """
        await db.execute(
            text(update_query),
            {"now": datetime.utcnow(), "session_id": session_id}
        )
        await db.commit()

    async def process_message(
        self,
        db: AsyncSession,
        session_token: str,
        user_message: str
    ) -> dict:
        """Process a user message and generate response"""

        # Get session
        session = await self.get_session(db, session_token)
        if not session:
            return {"error": "Invalid or expired session"}

        resumeid = session["resumeid"]
        session_id = session["id"]

        # Save user message
        intent = await rag_service.classify_intent(user_message)
        await self.save_message(db, session_id, "user", user_message, intent)

        # Get candidate context
        candidate_context = await candidate_service.get_candidate_by_resumeid(db, resumeid)
        if not candidate_context:
            candidate_context = {"resumeid": resumeid}

        # Get chat history
        chat_history = await self.get_chat_history(db, session_id)

        # Process based on intent
        response = await self._handle_intent(
            db=db,
            intent=intent,
            user_message=user_message,
            resumeid=resumeid,
            candidate_context=candidate_context,
            chat_history=chat_history
        )

        # Save assistant response
        await self.save_message(db, session_id, "assistant", response)

        return {
            "response": response,
            "intent": intent,
            "session_token": session_token
        }

    async def _handle_intent(
        self,
        db: AsyncSession,
        intent: str,
        user_message: str,
        resumeid: str,
        candidate_context: dict,
        chat_history: List[dict]
    ) -> str:
        """Handle message based on classified intent"""

        if intent == "status_check":
            # Get status data and include in context
            status_data = await candidate_service.get_application_status(db, resumeid)
            context_chunks = [{
                "doc_name": "Application Status",
                "chunk_text": self._format_status_data(status_data)
            }]

        elif intent == "job_search":
            # Search for relevant jobs
            jobs = await rag_service.search_jobs(db, user_message)
            context_chunks = [{
                "doc_name": "Job Search Results",
                "chunk_text": self._format_job_results(jobs)
            }]

        elif intent == "policy_query":
            # RAG search over policy documents
            context_chunks = await rag_service.retrieve_relevant_chunks(
                db, user_message, doc_type="policy"
            )

        elif intent == "offer_query":
            # RAG search over offer-related documents
            context_chunks = await rag_service.retrieve_relevant_chunks(
                db, user_message, doc_type="offer_letter"
            )
            # Also get offer status
            offers = await candidate_service.get_offer_status(db, resumeid)
            if offers:
                context_chunks.append({
                    "doc_name": "Your Offer Status",
                    "chunk_text": self._format_offer_data(offers)
                })

        elif intent == "document_upload":
            # Check if candidate is offered
            is_offered = await candidate_service.is_offered_candidate(db, resumeid)
            if is_offered:
                doc_status = await document_service.get_required_documents(db, resumeid)
                context_chunks = [{
                    "doc_name": "Document Requirements",
                    "chunk_text": self._format_document_status(doc_status)
                }]
            else:
                context_chunks = [{
                    "doc_name": "Document Upload",
                    "chunk_text": "Document upload is available only for candidates who have accepted an offer. Please accept your offer first to access this feature."
                }]

        elif intent == "survey":
            context_chunks = [{
                "doc_name": "Survey Information",
                "chunk_text": "We value your feedback! You can submit surveys through the web portal. Available surveys include: Candidate Experience Survey, Offer Decline Feedback, and Post-Joining Feedback."
            }]

        else:
            # General query - search all documents
            context_chunks = await rag_service.retrieve_relevant_chunks(
                db, user_message
            )

        # Generate response with context
        response = await rag_service.generate_response(
            query=user_message,
            context_chunks=context_chunks,
            candidate_context=candidate_context,
            chat_history=chat_history
        )

        return response

    def _format_status_data(self, status_data: dict) -> str:
        """Format status data for context"""
        if "error" in status_data:
            return "Unable to retrieve status information."

        candidate = status_data.get("candidate", {})
        interviews = status_data.get("interviews", [])
        offers = status_data.get("offers", [])

        text = f"""
Current Application Status:
- Status: {candidate.get('status', 'N/A')}
- Stage: {candidate.get('stage', 'N/A')}

"""
        if interviews:
            text += "Interview History:\n"
            for i in interviews[:3]:  # Last 3 interviews
                text += f"- Job {i['jobid']}: {i['status']} on {i['date'] or 'TBD'}\n"

        if offers:
            text += "\nOffer Information:\n"
            for o in offers[:2]:  # Last 2 offers
                text += f"- Job {o['jobid']}: {o['status']} (Acceptance: {o['acceptance_status']})\n"

        return text

    def _format_job_results(self, jobs: List[dict]) -> str:
        """Format job search results for context"""
        if not jobs:
            return "No matching jobs found at the moment."

        text = "Available Job Openings:\n\n"
        for job in jobs[:5]:
            text += f"""
Job ID: {job['jobid']}
Title: {job['title']}
Location: {job.get('location', 'Not specified')}
Description: {job.get('description', '')[:200]}...

"""
        return text

    def _format_offer_data(self, offers: List[dict]) -> str:
        """Format offer data for context"""
        if not offers:
            return "No offer information available."

        text = "Your Offer Details:\n"
        for o in offers:
            text += f"""
- Job ID: {o['jobid']}
- Offer Date: {o['offer_date'] or 'N/A'}
- Offer Status: {o['offer_status']}
- Acceptance Status: {o['acceptance_status']}
"""
        return text

    def _format_document_status(self, doc_status: dict) -> str:
        """Format document status for context"""
        docs = doc_status.get("documents", [])
        completion = doc_status.get("completion_percentage", 0)

        text = f"Document Submission Status ({completion:.0f}% complete):\n\n"
        for doc in docs:
            status = "✓ Uploaded" if doc["uploaded"] else "✗ Pending"
            if doc["uploaded"] and doc["verified"]:
                status = "✓ Verified"
            required = "(Required)" if doc["required"] else "(Optional)"
            text += f"- {doc['name']}: {status} {required}\n"

        text += "\nTo upload documents, please use the web portal or send them via WhatsApp."
        return text


chatbot_service = ChatbotService()
