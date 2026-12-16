"""CrewAI writing team. Each run sees only the current draft, source snippets, and critique."""

from app.core.config import get_settings, litellm_model_name

AUDIENCE_GUIDANCE = {
    "beginner": (
        "Write for a beginner who is new to this topic. Use plain language, "
        "short paragraphs, and define every jargon term that appears in the notes."
    ),
    "junior_developer": (
        "Write for a junior developer who can read code but is new to this specific topic. "
        "Keep terms precise and use only examples that appear in the notes."
    ),
}


def _scoped_brief(topic: str, audience: str, curated_context: str, draft: str, critique: str) -> str:
    guidance = AUDIENCE_GUIDANCE.get(audience, AUDIENCE_GUIDANCE["beginner"])
    current_draft = draft.strip() or "None. This is the first draft."
    latest_critique = critique.strip() or "None. This is the first pass."
    return (
        f"Topic: {topic}\n"
        f"Audience: {guidance}\n\n"
        "Use only the curated source notes below. Do not add facts, APIs, commands, "
        "or code that are not supported by those notes.\n\n"
        f"Curated source notes:\n{curated_context}\n\n"
        f"Current draft:\n{current_draft}\n\n"
        f"Critique to address:\n{latest_critique}"
    )


def generate_draft(
    topic: str,
    audience: str,
    curated_context: str,
    draft: str,
    critique: str,
) -> str:
    settings = get_settings()
    if not settings.google_api_key.strip():
        raise RuntimeError("GOOGLE_API_KEY is not set")

    from crewai import Agent, Crew, LLM, Process, Task

    llm = LLM(
        model=litellm_model_name(settings.gemini_model),
        api_key=settings.google_api_key,
        temperature=0.2,
        is_litellm=True,
    )
    brief = _scoped_brief(topic, audience, curated_context, draft, critique)

    outliner = Agent(
        role="Technical Outliner",
        goal="Create a logical 3-to-4 section outline for a study guide",
        backstory="You organize technical notes into a short teaching sequence.",
        llm=llm,
        verbose=False,
    )
    writer = Agent(
        role="Technical Writer",
        goal="Draft a study guide grounded only in the provided notes and outline",
        backstory="You write clear lessons and never invent facts beyond the source notes.",
        llm=llm,
        verbose=False,
    )
    code_specialist = Agent(
        role="Code and Syntax Specialist",
        goal="Check every code snippet for accuracy and completeness against the notes",
        backstory="You repair markdown code fences and reject examples that the notes do not support.",
        llm=llm,
        verbose=False,
    )
    editor = Agent(
        role="Editorial and Style Reviewer",
        goal="Refine readability, tone, and markdown layout for the target audience",
        backstory="You edit for a consistent teaching voice without adding new technical claims.",
        llm=llm,
        verbose=False,
    )

    outline_task = Task(
        description=(
            f"{brief}\n\n"
            "Produce a markdown outline with 3 or 4 sections. "
            "Each section needs a heading and one sentence on what it will teach from the notes."
        ),
        expected_output="A markdown outline with 3 or 4 sections.",
        agent=outliner,
    )
    write_task = Task(
        description=(
            f"{brief}\n\n"
            "Using the outline, write the full study guide in markdown. "
            "Stay inside the curated notes. If the critique names a problem, fix that problem."
        ),
        expected_output="A complete markdown study guide.",
        agent=writer,
        context=[outline_task],
    )
    code_task = Task(
        description=(
            f"{brief}\n\n"
            "Review the draft's code snippets and technical examples. "
            "Return the full markdown guide. Fix formatting and remove any example the notes do not support. "
            "If the draft has no code, return it unchanged aside from fence formatting."
        ),
        expected_output="The full markdown guide with checked code snippets.",
        agent=code_specialist,
        context=[write_task],
    )
    edit_task = Task(
        description=(
            f"{brief}\n\n"
            "Edit the guide for clarity, consistent tone, and clean markdown for the stated audience. "
            "Return only the final markdown guide, with no commentary."
        ),
        expected_output="The final markdown study guide.",
        agent=editor,
        context=[code_task],
    )

    crew = Crew(
        agents=[outliner, writer, code_specialist, editor],
        tasks=[outline_task, write_task, code_task, edit_task],
        process=Process.sequential,
        verbose=False,
        memory=False,
    )
    result = crew.kickoff()
    raw = getattr(result, "raw", None)
    text = raw if isinstance(raw, str) and raw.strip() else str(result)
    text = text.strip()
    if not text:
        raise RuntimeError("The writing team returned an empty draft")
    return text
