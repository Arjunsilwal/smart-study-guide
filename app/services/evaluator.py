"""Compare a draft with the curated source notes and return a pass/fail critique."""

import json
import re

from app.core.config import get_settings, litellm_model_name

JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _parse_verdict(text: str) -> tuple[bool, str]:
    cleaned = JSON_FENCE_RE.sub("", text.strip())
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Evaluator did not return JSON")
    payload = json.loads(cleaned[start : end + 1])
    passed = bool(payload.get("passed"))
    critique = str(payload.get("critique") or "").strip()
    return passed, critique[:4000]


def evaluate_draft(topic: str, audience: str, curated_context: str, draft: str) -> tuple[bool, str]:
    settings = get_settings()
    if not settings.google_api_key.strip():
        raise RuntimeError("GOOGLE_API_KEY is not set")

    import litellm

    prompt = (
        "You are a study-guide evaluator. Compare the draft to the curated source notes.\n"
        "Fail the draft if it states a fact, command, or code example that the notes do not support, "
        "or if the explanation is clearly too advanced or too vague for the audience.\n"
        "Pass it when the draft is accurate to the notes and readable for that audience.\n"
        'Return only JSON: {"passed": true or false, "critique": "specific fixes, or an empty string if it passed"}.\n\n'
        f"Topic: {topic}\n"
        f"Audience: {audience}\n\n"
        f"Curated source notes:\n{curated_context}\n\n"
        f"Draft:\n{draft}"
    )
    response = litellm.completion(
        model=litellm_model_name(settings.gemini_model),
        api_key=settings.google_api_key,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    content = response.choices[0].message.content or ""
    try:
        return _parse_verdict(content)
    except (ValueError, json.JSONDecodeError, TypeError):
        return False, "Evaluator could not confirm the draft. Revise it so every claim is tied to the notes."
