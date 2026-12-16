"""Gemini client for the Interactions API shown in Google AI Studio."""

import json
import time
from typing import Any
from urllib import error, request

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
RETRYABLE_STATUS = {429, 500, 503}
MAX_ATTEMPTS = 5


def _prompt_from_messages(messages: str | list[Any]) -> str:
    if isinstance(messages, str):
        return messages
    parts: list[str] = []
    for message in messages:
        if isinstance(message, str):
            parts.append(message)
            continue
        if isinstance(message, dict):
            role = str(message.get("role") or "user")
            content = message.get("content", "")
        else:
            role = str(getattr(message, "role", "user"))
            content = getattr(message, "content", "")
        if isinstance(content, list):
            content = " ".join(
                item.get("text", "") if isinstance(item, dict) else str(item) for item in content
            )
        parts.append(f"{role}: {content}")
    return "\n".join(parts).strip()


def _text_from_interaction(payload: dict[str, Any]) -> str:
    chunks: list[str] = []
    for step in payload.get("steps") or []:
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for block in step.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                chunks.append(str(block["text"]))
    text = "\n".join(chunks).strip()
    if text:
        return text
    status = payload.get("status") or "unknown"
    raise RuntimeError(f"Gemini returned no text (status={status})")


def _http_error_message(exc: error.HTTPError, api_key: str) -> str:
    detail = exc.read().decode(errors="replace")
    if api_key:
        detail = detail.replace(api_key, "[REDACTED]")
    return f"Gemini request failed ({exc.code}): {detail[:500]}"


def generate_text(prompt: str, model: str, api_key: str, timeout: int = 120) -> str:
    body = json.dumps({"model": model, "input": prompt}).encode()
    delay_seconds = 2
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        req = request.Request(
            INTERACTIONS_URL,
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout) as response:
                payload = json.loads(response.read().decode())
        except error.HTTPError as exc:
            message = _http_error_message(exc, api_key)
            last_error = RuntimeError(message)
            if exc.code not in RETRYABLE_STATUS or attempt == MAX_ATTEMPTS - 1:
                raise last_error from exc
            time.sleep(delay_seconds)
            delay_seconds *= 2
            continue
        if not isinstance(payload, dict):
            raise RuntimeError("Gemini returned an unexpected response")
        return _text_from_interaction(payload)
    raise last_error or RuntimeError("Gemini request failed")


class GeminiInteractionsLLM:
    """CrewAI calls this object. The request goes to the Interactions API."""

    def __new__(cls, model: str, api_key: str):
        from crewai.llms.base_llm import BaseLLM

        class _LLM(BaseLLM):
            def call(
                self,
                messages: str | list[Any],
                tools: list[Any] | None = None,
                callbacks: list[Any] | None = None,
                available_functions: dict[str, Any] | None = None,
                from_task: Any | None = None,
                from_agent: Any | None = None,
                response_model: type[Any] | None = None,
            ) -> str:
                prompt = _prompt_from_messages(messages)
                if not prompt:
                    raise ValueError("Gemini was called with an empty prompt")
                return generate_text(prompt, model=self.model, api_key=self.api_key or api_key)

        return _LLM(model=model, api_key=api_key)
