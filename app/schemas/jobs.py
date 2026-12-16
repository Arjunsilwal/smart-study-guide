from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Audience = Literal["beginner", "junior_developer"]


class JobCreate(BaseModel):
    document_id: int
    topic: str = Field(min_length=1, max_length=200)
    audience: Audience


class FeedbackIn(BaseModel):
    feedback: str = Field(min_length=1, max_length=4000)


class RevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    revision_number: int
    draft_markdown: str
    critique: str
    source: str
    created_at: datetime


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    topic: str
    audience: str
    status: str
    revision_count: int
    human_revision_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class JobDetail(JobSummary):
    curated_context: str | None
    final_markdown: str | None
    revisions: list[RevisionOut]
