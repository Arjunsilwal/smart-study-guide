"""Run a study-guide job until it pauses for a person, then resume it later."""

import logging
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.db import session as session_module
from app.db.models import Document, Job, JobStatus, Revision
from app.graph.runtime import runtime
from app.services.context import curate_context

logger = logging.getLogger(__name__)
HUMAN_REVISION_CAP = 5


def execute_job(job_id: int) -> None:
    _run(job_id, resume_payload=None)


def resume_job(job_id: int, payload: dict) -> None:
    _run(job_id, resume_payload=payload)


def _session_factory():
    # Look this up at call time. Importing SessionLocal directly keeps the
    # None value from before init_db() runs, and the job then stays Pending.
    return session_module.SessionLocal


def _run(job_id: int, resume_payload: dict | None) -> None:
    factory = _session_factory()
    if factory is None:
        return
    db = factory()
    try:
        _run_with_session(db, job_id, resume_payload)
    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        db.rollback()
        job = db.get(Job, job_id)
        if job is not None and job.status != JobStatus.APPROVED:
            job.status = JobStatus.FAILED
            job.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


def _run_with_session(db, job_id: int, resume_payload: dict | None) -> None:
    job = db.get(Job, job_id)
    if job is None:
        return
    if runtime.graph is None:
        raise RuntimeError("Workflow is not ready")
    settings = get_settings()
    if not settings.google_api_key.strip():
        raise RuntimeError("GOOGLE_API_KEY is not set")

    job.status = JobStatus.DRAFTING
    job.error_message = None
    db.commit()

    if resume_payload is None:
        document = db.get(Document, job.document_id)
        if document is None:
            raise RuntimeError("Source document is missing")
        raw_text = Path(document.storage_path).read_text(encoding="utf-8")
        curated = curate_context(raw_text, job.topic, job.audience)
        if not curated.strip():
            raise RuntimeError("No notes were found for that topic")
        job.curated_context = curated
        db.commit()
        graph_input = {
            "topic": job.topic,
            "audience": job.audience,
            "curated_context": curated,
            "draft": "",
            "critique": "",
            "revision_count": 0,
            "approval_status": "pending",
            "human_feedback": "",
            "human_decision": "",
            "critique_source": "",
            "draft_origin": "",
        }
    else:
        from langgraph.types import Command

        graph_input = Command(resume=resume_payload)

    config = {"configurable": {"thread_id": job.thread_id}, "recursion_limit": 50}
    with runtime.lock:
        for chunk in runtime.graph.stream(graph_input, config, stream_mode="updates"):
            _record_chunk(db, job, chunk)
        snapshot = runtime.graph.get_state(config)
    _apply_snapshot(db, job, snapshot)


def _record_chunk(db, job: Job, chunk) -> None:
    if not isinstance(chunk, dict):
        return
    if "mark_retry" in chunk and isinstance(chunk["mark_retry"], dict):
        job.revision_count = int(chunk["mark_retry"].get("revision_count") or 0)
        db.commit()
    evaluation = chunk.get("evaluate")
    if isinstance(evaluation, dict):
        _save_revision(
            db,
            job,
            evaluation.get("draft") or "",
            evaluation.get("critique") or "",
            evaluation.get("draft_origin") or "initial",
        )


def _save_revision(db, job: Job, draft: str, critique: str, source: str) -> None:
    if not draft.strip():
        return
    latest = db.scalar(
        select(Revision).where(Revision.job_id == job.id).order_by(Revision.revision_number.desc())
    )
    if (
        latest is not None
        and latest.draft_markdown == draft
        and latest.critique == critique
        and latest.source == source
    ):
        return
    number = 1 if latest is None else latest.revision_number + 1
    db.add(
        Revision(
            job_id=job.id,
            revision_number=number,
            draft_markdown=draft,
            critique=critique,
            source=source,
        )
    )
    db.commit()


def _has_interrupt(snapshot) -> bool:
    if getattr(snapshot, "interrupts", None):
        return True
    for task in getattr(snapshot, "tasks", None) or []:
        if getattr(task, "interrupts", None):
            return True
    return False


def _apply_snapshot(db, job: Job, snapshot) -> None:
    values = dict(snapshot.values or {})
    job.revision_count = int(values.get("revision_count") or 0)
    _save_revision(
        db,
        job,
        values.get("draft") or "",
        values.get("critique") or "",
        values.get("draft_origin") or "initial",
    )
    next_nodes = tuple(snapshot.next or ())
    if _has_interrupt(snapshot) or "human_review" in next_nodes:
        job.status = JobStatus.REVIEWING
        job.error_message = None
    elif values.get("approval_status") == "approved" or values.get("human_decision") == "approve":
        job.status = JobStatus.APPROVED
        job.final_markdown = values.get("draft") or ""
        job.error_message = None
    else:
        job.status = JobStatus.FAILED
        job.error_message = job.error_message or "The workflow stopped before review."
    db.commit()
