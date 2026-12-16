"""Pull only the note sections that match the requested topic."""

import re

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$", re.MULTILINE)
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "this",
    "that",
    "into",
    "your",
    "about",
    "using",
    "are",
    "was",
    "how",
}


def split_sections(text: str) -> list[dict[str, str]]:
    matches = list(HEADING_RE.finditer(text))
    if not matches:
        body = text.strip()
        return [{"title": "Notes", "body": body, "heading": "# Notes"}] if body else []

    sections: list[dict[str, str]] = []
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append({"title": "Preamble", "body": preamble, "heading": "# Preamble"})

    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections.append(
            {
                "title": match.group(2).strip(),
                "body": text[start:end].strip(),
                "heading": match.group(0).strip(),
            }
        )
    return sections


def _tokens(value: str) -> set[str]:
    return {
        token
        for token in TOKEN_RE.findall(value.lower())
        if len(token) >= 3 and token not in STOPWORDS
    }


def curate_context(text: str, topic: str, audience: str, max_chars: int = 8000) -> str:
    """Return source snippets for one topic.

    The audience is accepted so every job scopes retrieval with the reader
    in mind. The returned text stays limited to the original notes. Tone and
    difficulty are applied later by the writing crew, not by rewriting facts.
    """
    if not isinstance(audience, str) or not audience.strip():
        raise ValueError("audience is required")

    sections = split_sections(text)
    if not sections:
        return ""

    topic_tokens = _tokens(topic)
    scored: list[tuple[int, int, dict[str, str]]] = []
    for index, section in enumerate(sections):
        haystack = _tokens(f"{section['title']}\n{section['body']}")
        score = len(topic_tokens & haystack) if topic_tokens else 0
        scored.append((score, index, section))

    positive = [item for item in scored if item[0] > 0]
    chosen = positive or [max(scored, key=lambda item: (item[0], -item[1]))]
    chosen.sort(key=lambda item: item[1])

    parts: list[str] = []
    total = 0
    for _score, _index, section in chosen:
        block = f"{section['heading']}\n\n{section['body']}".strip()
        if parts and total + len(block) + 2 > max_chars:
            break
        if not parts and len(block) > max_chars:
            block = block[:max_chars].rstrip()
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)
