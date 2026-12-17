from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.graph.workflow import build_graph


def _initial_state() -> dict:
    return {
        "topic": "git branching",
        "audience": "beginner",
        "curated_context": "git switch -c topic-notes",
        "draft": "",
        "critique": "",
        "revision_count": 0,
        "approval_status": "pending",
        "human_feedback": "",
        "human_decision": "",
        "critique_source": "",
        "draft_origin": "",
    }


def test_review_pauses_for_feedback_then_approval(monkeypatch):
    drafts: list[str] = []

    def fake_draft(**_kwargs):
        drafts.append(f"draft {len(drafts) + 1}")
        return drafts[-1]

    monkeypatch.setattr("app.agents.crew.generate_draft", fake_draft)
    monkeypatch.setattr("app.services.evaluator.evaluate_draft", lambda **_kwargs: (True, ""))

    graph = build_graph(MemorySaver())
    config = {"configurable": {"thread_id": "review-1"}}
    graph.invoke(_initial_state(), config)

    paused = graph.get_state(config)
    assert paused.next == ("human_review",)
    assert paused.tasks[0].interrupts

    graph.invoke(Command(resume={"action": "revise", "feedback": "Mention merge conflicts."}), config)
    revised = graph.get_state(config)
    assert drafts == ["draft 1", "draft 2"]
    assert revised.next == ("human_review",)
    assert revised.values["human_feedback"] == "Mention merge conflicts."

    graph.invoke(Command(resume={"action": "approve"}), config)
    approved = graph.get_state(config)
    assert approved.next == ()
    assert approved.values["approval_status"] == "approved"
    assert approved.values["draft"] == "draft 2"
