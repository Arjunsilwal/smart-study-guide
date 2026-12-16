def test_workflow_compiles_with_a_checkpointer():
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph.workflow import build_graph

    graph = build_graph(MemorySaver())
    node_names = set(graph.nodes)
    assert {"run_crew", "evaluate", "mark_retry", "human_review"} <= node_names
