from langgraph.graph import END, START, StateGraph

from app.graph.routing import route_after_eval, route_after_human
from app.graph.state import GuideState


def run_crew(state: GuideState) -> dict:
    from app.agents.crew import generate_draft

    if state.get("human_decision") == "revise" and state.get("human_feedback"):
        origin = "human"
    elif int(state.get("revision_count") or 0) > 0 or state.get("critique"):
        origin = "auto"
    else:
        origin = "initial"

    draft = generate_draft(
        topic=state["topic"],
        audience=state["audience"],
        curated_context=state["curated_context"],
        draft=state.get("draft") or "",
        critique=state.get("critique") or "",
    )
    return {"draft": draft, "draft_origin": origin, "human_decision": ""}


def evaluate(state: GuideState) -> dict:
    from app.services.evaluator import evaluate_draft

    passed, critique = evaluate_draft(
        topic=state["topic"],
        audience=state["audience"],
        curated_context=state["curated_context"],
        draft=state.get("draft") or "",
    )
    if state.get("draft_origin") == "human" and state.get("human_feedback"):
        critique = (
            f"Human feedback: {state['human_feedback']}\n\n"
            f"Evaluator: {critique or 'No further issues.'}"
        )
    return {
        "approval_status": "passed" if passed else "failed",
        "critique": critique,
        "critique_source": "evaluator",
        "draft": state.get("draft") or "",
        "draft_origin": state.get("draft_origin") or "initial",
    }


def mark_retry(state: GuideState) -> dict:
    return {"revision_count": int(state.get("revision_count") or 0) + 1}


def human_review(state: GuideState) -> dict:
    from langgraph.types import interrupt

    decision = interrupt(
        {
            "draft": state.get("draft") or "",
            "critique": state.get("critique") or "",
            "revision_count": int(state.get("revision_count") or 0),
            "approval_status": state.get("approval_status") or "pending",
        }
    )
    action = (decision or {}).get("action")
    if action == "approve":
        return {
            "human_decision": "approve",
            "approval_status": "approved",
            "human_feedback": "",
        }
    feedback = str((decision or {}).get("feedback") or "").strip()
    return {
        "human_decision": "revise",
        "human_feedback": feedback,
        "critique": feedback,
        "critique_source": "human",
        "approval_status": "pending",
    }


def build_graph(checkpointer):
    graph = StateGraph(GuideState)
    graph.add_node("run_crew", run_crew)
    graph.add_node("evaluate", evaluate)
    graph.add_node("mark_retry", mark_retry)
    graph.add_node("human_review", human_review)
    graph.add_edge(START, "run_crew")
    graph.add_edge("run_crew", "evaluate")
    graph.add_conditional_edges(
        "evaluate",
        route_after_eval,
        {"retry": "mark_retry", "human_review": "human_review"},
    )
    graph.add_edge("mark_retry", "run_crew")
    graph.add_conditional_edges(
        "human_review",
        route_after_human,
        {"run_crew": "run_crew", "end": END},
    )
    return graph.compile(checkpointer=checkpointer)
