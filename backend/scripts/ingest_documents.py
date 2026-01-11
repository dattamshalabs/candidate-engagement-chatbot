#!/usr/bin/env python3
"""
Document Ingestion Script for RAG

This script processes PDF documents (company policies, benefits, etc.)
and stores their embeddings in PostgreSQL using pgvector.

Usage:
    python scripts/ingest_documents.py --docs-dir /path/to/pdfs
    python scripts/ingest_documents.py --single-doc /path/to/policy.pdf --doc-type policy
"""

import argparse
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from pypdf import PdfReader
import voyageai
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

# Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/turbohire")
VOYAGE_API_KEY = os.getenv("VOYAGE_API_KEY")

# Initialize clients
voyage_client = voyageai.Client(api_key=VOYAGE_API_KEY)
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)

# Document type mappings
DOC_TYPE_MAPPING = {
    "policy": ["policy", "policies", "handbook", "guideline"],
    "benefits": ["benefit", "benefits", "insurance", "health", "leave"],
    "onboarding": ["onboard", "onboarding", "day1", "day-1", "first-day", "induction"],
    "offer_letter": ["offer", "compensation", "salary", "ctc"],
}


def detect_doc_type(filename: str) -> str:
    """Detect document type from filename"""
    filename_lower = filename.lower()
    for doc_type, keywords in DOC_TYPE_MAPPING.items():
        if any(keyword in filename_lower for keyword in keywords):
            return doc_type
    return "general"


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from PDF file"""
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks"""
    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size

        # Try to break at sentence boundary
        if end < len(text):
            # Look for sentence end (.!?) within overlap range
            for i in range(min(overlap, len(text) - end)):
                if text[end + i] in '.!?\n':
                    end = end + i + 1
                    break

        chunk = text[start:end].strip()
        if chunk:  # Only add non-empty chunks
            chunks.append(chunk)

        start = end - overlap

    return chunks


def get_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for text chunks using Voyage AI"""
    result = voyage_client.embed(
        texts=texts,
        model="voyage-2",
        input_type="document"
    )
    return result.embeddings


def ingest_document(pdf_path: str, doc_type: str = None) -> dict:
    """Ingest a single PDF document"""
    filename = os.path.basename(pdf_path)
    print(f"Processing: {filename}")

    # Detect doc type if not provided
    if not doc_type:
        doc_type = detect_doc_type(filename)
    print(f"  Document type: {doc_type}")

    # Extract and chunk text
    text = extract_text_from_pdf(pdf_path)
    chunks = chunk_text(text)
    print(f"  Extracted {len(chunks)} chunks")

    if not chunks:
        print(f"  Warning: No text extracted from {filename}")
        return {"filename": filename, "status": "empty", "chunks": 0}

    # Generate embeddings in batches (Voyage AI limit)
    all_embeddings = []
    batch_size = 128

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        embeddings = get_embeddings(batch)
        all_embeddings.extend(embeddings)
        print(f"  Generated embeddings for chunks {i+1}-{min(i+batch_size, len(chunks))}")

    # Store in database
    session = Session()
    try:
        # Delete existing entries for this document
        session.execute(
            text("DELETE FROM document_embeddings WHERE doc_name = :doc_name"),
            {"doc_name": filename}
        )

        # Insert new entries
        for idx, (chunk, embedding) in enumerate(zip(chunks, all_embeddings)):
            session.execute(
                text("""
                    INSERT INTO document_embeddings
                    (doc_name, doc_type, chunk_index, chunk_text, embedding, metadata)
                    VALUES (:doc_name, :doc_type, :chunk_index, :chunk_text, :embedding, :metadata)
                """),
                {
                    "doc_name": filename,
                    "doc_type": doc_type,
                    "chunk_index": idx,
                    "chunk_text": chunk,
                    "embedding": str(embedding),
                    "metadata": f'{{"source": "{pdf_path}", "page_estimate": {idx // 2 + 1}}}'
                }
            )

        session.commit()
        print(f"  Stored {len(chunks)} embeddings in database")

        return {"filename": filename, "status": "success", "chunks": len(chunks)}

    except Exception as e:
        session.rollback()
        print(f"  Error storing embeddings: {e}")
        return {"filename": filename, "status": "error", "error": str(e)}

    finally:
        session.close()


def ingest_directory(docs_dir: str) -> list[dict]:
    """Ingest all PDFs from a directory"""
    results = []
    pdf_files = list(Path(docs_dir).glob("**/*.pdf"))

    print(f"Found {len(pdf_files)} PDF files")

    for pdf_path in pdf_files:
        result = ingest_document(str(pdf_path))
        results.append(result)

    return results


def ingest_jobs(jobs_data: list[dict]) -> int:
    """Ingest job listings for semantic search"""
    print(f"Ingesting {len(jobs_data)} jobs...")

    # Prepare texts for embedding
    texts = []
    for job in jobs_data:
        text = f"{job['title']} {job.get('description', '')} {job.get('requirements', '')} {job.get('location', '')}"
        texts.append(text)

    # Generate embeddings
    embeddings = []
    batch_size = 128
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        batch_embeddings = get_embeddings(batch)
        embeddings.extend(batch_embeddings)

    # Store in database
    session = Session()
    try:
        for job, embedding in zip(jobs_data, embeddings):
            session.execute(
                text("""
                    INSERT INTO job_embeddings
                    (jobid, title, description, location, requirements, embedding)
                    VALUES (:jobid, :title, :description, :location, :requirements, :embedding)
                    ON CONFLICT (jobid) DO UPDATE SET
                        title = :title,
                        description = :description,
                        location = :location,
                        requirements = :requirements,
                        embedding = :embedding,
                        updated_at = NOW()
                """),
                {
                    "jobid": job["jobid"],
                    "title": job["title"],
                    "description": job.get("description", ""),
                    "location": job.get("location", ""),
                    "requirements": job.get("requirements", ""),
                    "embedding": str(embedding)
                }
            )

        session.commit()
        print(f"Stored {len(jobs_data)} job embeddings")
        return len(jobs_data)

    except Exception as e:
        session.rollback()
        print(f"Error storing job embeddings: {e}")
        raise

    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description="Ingest documents for RAG")
    parser.add_argument("--docs-dir", help="Directory containing PDF documents")
    parser.add_argument("--single-doc", help="Path to single PDF document")
    parser.add_argument("--doc-type", help="Document type (policy, benefits, onboarding, offer_letter)")
    parser.add_argument("--sync-jobs", action="store_true", help="Sync job listings from database")

    args = parser.parse_args()

    if args.single_doc:
        result = ingest_document(args.single_doc, args.doc_type)
        print(f"\nResult: {result}")

    elif args.docs_dir:
        results = ingest_directory(args.docs_dir)
        print(f"\n=== Summary ===")
        success = sum(1 for r in results if r["status"] == "success")
        print(f"Successfully processed: {success}/{len(results)}")

    elif args.sync_jobs:
        # Sync jobs from existing turbohire_jobs_data
        session = Session()
        result = session.execute(text("""
            SELECT jobid, jobstatus as title, '' as description, '' as location, '' as requirements
            FROM turbohire_jobs_data
            WHERE jobstatus = 'Open'
        """))
        jobs = [dict(row._mapping) for row in result]
        session.close()

        if jobs:
            ingest_jobs(jobs)
        else:
            print("No open jobs found to sync")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
