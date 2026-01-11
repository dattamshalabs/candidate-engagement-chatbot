from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import List

from app.models.database import get_db
from app.schemas.schemas import JobSearchQuery, JobResult
from app.services.rag_service import rag_service

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("/search", response_model=List[JobResult])
async def search_jobs(
    query: JobSearchQuery,
    db: AsyncSession = Depends(get_db)
):
    """Search for jobs using semantic search"""
    jobs = await rag_service.search_jobs(db, query.query, query.limit)
    return [JobResult(**job) for job in jobs]


@router.get("/open")
async def get_open_jobs(
    db: AsyncSession = Depends(get_db),
    limit: int = 20,
    offset: int = 0
):
    """Get all open jobs"""
    query = """
        SELECT
            je.jobid, je.title, je.description, je.location, je.requirements
        FROM job_embeddings je
        JOIN turbohire_jobs_data jd ON je.jobid = jd.jobid
        WHERE jd.jobstatus = 'Open'
        ORDER BY je.created_at DESC
        LIMIT :limit OFFSET :offset
    """
    result = await db.execute(text(query), {"limit": limit, "offset": offset})
    rows = result.fetchall()

    return [
        {
            "jobid": row.jobid,
            "title": row.title,
            "description": row.description,
            "location": row.location,
            "requirements": row.requirements
        }
        for row in rows
    ]


@router.get("/{job_id}")
async def get_job_details(
    job_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get details for a specific job"""
    query = """
        SELECT
            je.jobid, je.title, je.description, je.location, je.requirements,
            jd.jobstatus
        FROM job_embeddings je
        JOIN turbohire_jobs_data jd ON je.jobid = jd.jobid
        WHERE je.jobid = :jobid
    """
    result = await db.execute(text(query), {"jobid": job_id})
    row = result.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "jobid": row.jobid,
        "title": row.title,
        "description": row.description,
        "location": row.location,
        "requirements": row.requirements,
        "status": row.jobstatus
    }
