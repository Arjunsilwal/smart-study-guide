from typing import TypedDict


class GuideState(TypedDict):
    topic: str
    audience: str
    curated_context: str
    draft: str
    critique: str
    revision_count: int
    approval_status: str
    human_feedback: str
    human_decision: str
    critique_source: str
    draft_origin: str
