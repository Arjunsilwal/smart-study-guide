"""LangGraph edges. Automatic evaluator retries stop after two loops."""

AUTO_RETRY_CAP = 2


def route_after_eval(state: dict) -> str:
    if state.get("approval_status") == "passed":
        return "human_review"
    if int(state.get("revision_count") or 0) >= AUTO_RETRY_CAP:
        return "human_review"
    return "retry"


def route_after_human(state: dict) -> str:
    if state.get("human_decision") == "approve":
        return "end"
    return "run_crew"
