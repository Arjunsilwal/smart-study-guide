import re
import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.documents import get_owned_document
from app.core.deps import get_current_user
from app.db.models import Job, JobStatus, Revision, User
from app.db.session import get_db
from app.schemas.jobs import FeedbackIn, JobCreate, JobDetail, JobSummary
from app.services.runner import HUMAN_REVISION_CAP, execute_job, resume_job

router = APIRouter()


def get_owned_job(db: Session, user: User, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def _detail(db: Session, job: Job) -> JobDetail:
    revisions = list(
        db.scalars(
            select(Revision).where(Revision.job_id == job.id).order_by(Revision.revision_number.asc())
        ).all()
    )
    summary = JobSummary.model_validate(job).model_dump()
    return JobDetail(
        **summary,
        curated_context=job.curated_context,
        final_markdown=job.final_markdown,
        revisions=revisions,
    )


@router.post("", response_model=JobSummary, status_code=201)
def create_job(
    body: JobCreate,
    background: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    get_owned_document(db, user, body.document_id)
    job = Job(
        user_id=user.id,
        document_id=body.document_id,
        topic=body.topic.strip(),
        audience=body.audience,
        status=JobStatus.PENDING,
        thread_id=str(uuid.uuid4()),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background.add_task(execute_job, job.id)
    return job


@router.get("", response_model=list[JobSummary])
def list_jobs(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Job]:
    return list(
        db.scalars(select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc())).all()
    )


@router.get("/{job_id}", response_model=JobDetail)
def get_job(
    job_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobDetail:
    return _detail(db, get_owned_job(db, user, job_id))


@router.post("/{job_id}/feedback", response_model=JobSummary)
def submit_feedback(
    job_id: int,
    body: FeedbackIn,
    background: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    job = get_owned_job(db, user, job_id)
    if job.status != JobStatus.REVIEWING:
        raise HTTPException(status_code=409, detail="Job is not waiting for review")
    if job.human_revision_count >= HUMAN_REVISION_CAP:
        raise HTTPException(
            status_code=409,
            detail="Revision limit reached. Approve the guide or start a new job.",
        )
    job.human_revision_count += 1
    job.status = JobStatus.DRAFTING
    job.error_message = None
    db.commit()
    background.add_task(resume_job, job.id, {"action": "revise", "feedback": body.feedback.strip()})
    db.refresh(job)
    return job


@router.post("/{job_id}/approve", response_model=JobSummary)
def approve_job(
    job_id: int,
    background: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    job = get_owned_job(db, user, job_id)
    if job.status != JobStatus.REVIEWING:
        raise HTTPException(status_code=409, detail="Job is not waiting for review")
    job.status = JobStatus.DRAFTING
    job.error_message = None
    db.commit()
    background.add_task(resume_job, job.id, {"action": "approve"})
    db.refresh(job)
    return job


@router.get("/{job_id}/download")
def download_job(
    job_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    job = get_owned_job(db, user, job_id)
    if job.status != JobStatus.APPROVED or not job.final_markdown:
        raise HTTPException(status_code=409, detail="The guide is not approved yet")
    slug = re.sub(r"[^a-z0-9]+", "-", job.topic.lower()).strip("-") or "study-guide"
    return Response(
        content=job.final_markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}.md"'},
    )
