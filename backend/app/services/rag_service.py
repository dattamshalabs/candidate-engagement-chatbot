import voyageai
from anthropic import Anthropic
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.config import settings

# Initialize clients
anthropic_client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
voyage_client = voyageai.Client(api_key=settings.VOYAGE_API_KEY)


class RAGService:
    """RAG service for document retrieval and response generation"""

    def __init__(self):
        self.embedding_model = "voyage-2"  # Voyage AI model
        self.llm_model = "claude-sonnet-4-20250514"
        self.max_context_chunks = 5

    async def get_embedding(self, text: str) -> List[float]:
        """Generate embedding for text using Voyage AI"""
        result = voyage_client.embed(
            texts=[text],
            model=self.embedding_model,
            input_type="query"
        )
        return result.embeddings[0]

    async def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        result = voyage_client.embed(
            texts=texts,
            model=self.embedding_model,
            input_type="document"
        )
        return result.embeddings

    async def retrieve_relevant_chunks(
        self,
        db: AsyncSession,
        query: str,
        doc_type: Optional[str] = None,
        limit: int = 5
    ) -> List[dict]:
        """Retrieve relevant document chunks using vector similarity"""
        query_embedding = await self.get_embedding(query)

        # Build the SQL query with pgvector
        base_query = """
            SELECT
                id, doc_name, doc_type, chunk_text, metadata,
                1 - (embedding <=> :embedding::vector) as similarity
            FROM document_embeddings
            WHERE 1=1
        """

        if doc_type:
            base_query += " AND doc_type = :doc_type"

        base_query += """
            ORDER BY embedding <=> :embedding::vector
            LIMIT :limit
        """

        params = {
            "embedding": str(query_embedding),
            "limit": limit
        }
        if doc_type:
            params["doc_type"] = doc_type

        result = await db.execute(text(base_query), params)
        rows = result.fetchall()

        return [
            {
                "id": row.id,
                "doc_name": row.doc_name,
                "doc_type": row.doc_type,
                "chunk_text": row.chunk_text,
                "metadata": row.metadata,
                "similarity": row.similarity
            }
            for row in rows
        ]

    async def search_jobs(
        self,
        db: AsyncSession,
        query: str,
        limit: int = 5
    ) -> List[dict]:
        """Search jobs using semantic similarity"""
        query_embedding = await self.get_embedding(query)

        sql = """
            SELECT
                je.jobid, je.title, je.description, je.location, je.requirements,
                jd.jobstatus,
                1 - (je.embedding <=> :embedding::vector) as similarity
            FROM job_embeddings je
            JOIN turbohire_jobs_data jd ON je.jobid = jd.jobid
            WHERE jd.jobstatus = 'Open'
            ORDER BY je.embedding <=> :embedding::vector
            LIMIT :limit
        """

        result = await db.execute(
            text(sql),
            {"embedding": str(query_embedding), "limit": limit}
        )
        rows = result.fetchall()

        return [
            {
                "jobid": row.jobid,
                "title": row.title,
                "description": row.description,
                "location": row.location,
                "requirements": row.requirements,
                "similarity": row.similarity
            }
            for row in rows
        ]

    def build_system_prompt(self, candidate_context: dict) -> str:
        """Build system prompt with candidate context"""
        return f"""You are a helpful HR assistant for candidate engagement. You help candidates with:
1. Application and interview status updates
2. Job search and recommendations
3. Company policy questions (benefits, onboarding, work culture)
4. Pre-joining document submissions
5. General queries about their offer and joining process

Current candidate context:
- Resume ID: {candidate_context.get('resumeid', 'Unknown')}
- Email: {candidate_context.get('email', 'Unknown')}
- Current Status: {candidate_context.get('status', 'Unknown')}
- Current Stage: {candidate_context.get('stage', 'Unknown')}

Guidelines:
- Be friendly, professional, and helpful
- If you don't have specific information, say so clearly
- For sensitive matters (salary negotiation, offer changes), direct them to HR
- Keep responses concise but informative
- If candidate asks about status, provide specific details from their records
- For policy questions, cite the relevant policy document"""

    async def generate_response(
        self,
        query: str,
        context_chunks: List[dict],
        candidate_context: dict,
        chat_history: List[dict]
    ) -> str:
        """Generate response using Claude with RAG context"""

        # Build context from retrieved chunks
        rag_context = ""
        if context_chunks:
            rag_context = "\n\n---\nRelevant Information from Company Documents:\n"
            for chunk in context_chunks:
                rag_context += f"\n[From {chunk['doc_name']}]:\n{chunk['chunk_text']}\n"

        system_prompt = self.build_system_prompt(candidate_context)
        if rag_context:
            system_prompt += rag_context

        # Build messages with history
        messages = []
        for msg in chat_history[-10:]:  # Last 10 messages for context
            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        messages.append({"role": "user", "content": query})

        response = anthropic_client.messages.create(
            model=self.llm_model,
            max_tokens=1024,
            system=system_prompt,
            messages=messages
        )

        return response.content[0].text

    async def classify_intent(self, query: str) -> str:
        """Classify the user's intent to route appropriately"""
        response = anthropic_client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=50,
            system="""Classify the user's intent into one of these categories:
- status_check: Asking about application/interview status
- job_search: Looking for job openings
- policy_query: Questions about company policies, benefits, onboarding
- document_upload: Wants to upload or manage documents
- survey: Related to surveys or feedback
- offer_query: Questions about their offer letter or terms
- general: General conversation or unclear intent

Respond with ONLY the category name.""",
            messages=[{"role": "user", "content": query}]
        )
        return response.content[0].text.strip().lower()


rag_service = RAGService()
