from pathlib import Path

from app.services.context import curate_context

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "multi_topic_notes.md"


def test_curate_keeps_only_the_requested_topic():
    notes = SAMPLE.read_text(encoding="utf-8")
    curated = curate_context(notes, "git branching", "beginner")

    assert "git switch -c topic-notes" in curated
    assert "def greet" not in curated
    assert "404 Not Found" not in curated


def test_curate_rejects_a_blank_audience():
    try:
        curate_context("# Git branching\n\nUse git branch.\n", "git", "  ")
    except ValueError as exc:
        assert "audience" in str(exc)
    else:
        raise AssertionError("blank audience should be rejected")
