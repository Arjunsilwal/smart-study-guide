from app.graph.routing import AUTO_RETRY_CAP, route_after_eval, route_after_human


def test_evaluator_retries_are_capped_at_two():
    assert AUTO_RETRY_CAP == 2
    assert route_after_eval({"approval_status": "failed", "revision_count": 0}) == "retry"
    assert route_after_eval({"approval_status": "failed", "revision_count": 1}) == "retry"
    assert route_after_eval({"approval_status": "failed", "revision_count": 2}) == "human_review"


def test_passing_draft_goes_to_the_human_gate():
    assert route_after_eval({"approval_status": "passed", "revision_count": 0}) == "human_review"


def test_human_decision_routes():
    assert route_after_human({"human_decision": "approve"}) == "end"
    assert route_after_human({"human_decision": "revise"}) == "run_crew"
