import boto3
from botocore.exceptions import ClientError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List, BinaryIO
from datetime import datetime
import uuid
from app.core.config import settings
from app.models.models import DocumentUpload


class DocumentService:
    """Service for document upload and management"""

    def __init__(self):
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION
        )
        self.bucket_name = settings.S3_BUCKET_NAME

    def _generate_s3_key(self, resumeid: str, doc_type: str, filename: str) -> str:
        """Generate unique S3 key for document"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        extension = filename.split('.')[-1] if '.' in filename else 'pdf'
        return f"candidates/{resumeid}/{doc_type}/{timestamp}_{unique_id}.{extension}"

    async def upload_document(
        self,
        db: AsyncSession,
        resumeid: str,
        doc_type: str,
        file: BinaryIO,
        filename: str,
        file_size: int,
        mime_type: str
    ) -> dict:
        """Upload document to S3 and save metadata"""
        s3_key = self._generate_s3_key(resumeid, doc_type, filename)

        try:
            # Upload to S3
            self.s3_client.upload_fileobj(
                file,
                self.bucket_name,
                s3_key,
                ExtraArgs={
                    'ContentType': mime_type,
                    'Metadata': {
                        'resumeid': resumeid,
                        'doc_type': doc_type,
                        'original_filename': filename
                    }
                }
            )

            # Save metadata to database
            insert_query = """
                INSERT INTO document_uploads
                (resumeid, doc_type, s3_key, original_filename, file_size, mime_type, uploaded_at)
                VALUES (:resumeid, :doc_type, :s3_key, :filename, :file_size, :mime_type, :uploaded_at)
                RETURNING id
            """
            result = await db.execute(
                text(insert_query),
                {
                    "resumeid": resumeid,
                    "doc_type": doc_type,
                    "s3_key": s3_key,
                    "filename": filename,
                    "file_size": file_size,
                    "mime_type": mime_type,
                    "uploaded_at": datetime.utcnow()
                }
            )
            await db.commit()
            doc_id = result.fetchone()[0]

            return {
                "success": True,
                "document_id": doc_id,
                "s3_key": s3_key,
                "message": f"Document '{filename}' uploaded successfully"
            }

        except ClientError as e:
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to upload document to storage"
            }

    async def get_candidate_documents(
        self,
        db: AsyncSession,
        resumeid: str
    ) -> List[dict]:
        """Get all documents uploaded by a candidate"""
        query = """
            SELECT id, doc_type, original_filename, file_size, uploaded_at, verified
            FROM document_uploads
            WHERE resumeid = :resumeid
            ORDER BY uploaded_at DESC
        """
        result = await db.execute(text(query), {"resumeid": resumeid})
        rows = result.fetchall()

        return [
            {
                "id": row.id,
                "doc_type": row.doc_type,
                "filename": row.original_filename,
                "file_size": row.file_size,
                "uploaded_at": row.uploaded_at.isoformat() if row.uploaded_at else None,
                "verified": row.verified
            }
            for row in rows
        ]

    def get_download_url(self, s3_key: str, expires_in: int = 3600) -> Optional[str]:
        """Generate presigned URL for document download"""
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': s3_key
                },
                ExpiresIn=expires_in
            )
            return url
        except ClientError:
            return None

    async def delete_document(
        self,
        db: AsyncSession,
        document_id: int,
        resumeid: str
    ) -> dict:
        """Delete a document (only by the owner)"""
        # Get the document
        query = """
            SELECT s3_key FROM document_uploads
            WHERE id = :doc_id AND resumeid = :resumeid
        """
        result = await db.execute(
            text(query),
            {"doc_id": document_id, "resumeid": resumeid}
        )
        row = result.fetchone()

        if not row:
            return {"success": False, "message": "Document not found"}

        try:
            # Delete from S3
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=row.s3_key
            )

            # Delete from database
            delete_query = """
                DELETE FROM document_uploads
                WHERE id = :doc_id AND resumeid = :resumeid
            """
            await db.execute(
                text(delete_query),
                {"doc_id": document_id, "resumeid": resumeid}
            )
            await db.commit()

            return {"success": True, "message": "Document deleted successfully"}

        except ClientError as e:
            return {"success": False, "message": str(e)}

    async def get_required_documents(self, db: AsyncSession, resumeid: str) -> dict:
        """Get list of required documents and their upload status"""
        required_docs = [
            {"type": "id_proof", "name": "Government ID Proof", "required": True},
            {"type": "address_proof", "name": "Address Proof", "required": True},
            {"type": "education", "name": "Education Certificates", "required": True},
            {"type": "experience", "name": "Experience Letters", "required": False},
            {"type": "pan_card", "name": "PAN Card", "required": True},
            {"type": "bank_details", "name": "Bank Account Details", "required": True},
            {"type": "photo", "name": "Passport Photo", "required": True},
        ]

        # Get uploaded documents
        uploaded = await self.get_candidate_documents(db, resumeid)
        uploaded_types = {doc["doc_type"] for doc in uploaded}

        result = []
        for doc in required_docs:
            result.append({
                **doc,
                "uploaded": doc["type"] in uploaded_types,
                "verified": next(
                    (d["verified"] for d in uploaded if d["doc_type"] == doc["type"]),
                    False
                )
            })

        return {
            "documents": result,
            "completion_percentage": len(
                [d for d in result if d["uploaded"]]
            ) / len(required_docs) * 100
        }


document_service = DocumentService()
