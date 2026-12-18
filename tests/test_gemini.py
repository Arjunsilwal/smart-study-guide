import io
import json
from urllib import error

from app.services.gemini import generate_text


def test_gemini_retries_when_the_model_is_busy(monkeypatch):
    calls = {"n": 0}

    class Response:
        def read(self):
            return json.dumps(
                {
                    "steps": [
                        {"type": "model_output", "content": [{"type": "text", "text": "pong"}]}
                    ]
                }
            ).encode()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    def fake_urlopen(req, timeout=0):
        calls["n"] += 1
        if calls["n"] < 3:
            raise error.HTTPError(
                req.full_url,
                503,
                "busy",
                hdrs=None,
                fp=io.BytesIO(b'{"error":{"message":"busy"}}'),
            )
        return Response()

    monkeypatch.setattr("app.services.gemini.request.urlopen", fake_urlopen)
    monkeypatch.setattr("app.services.gemini.time.sleep", lambda _seconds: None)

    assert generate_text("hi", model="gemini-3.5-flash-lite", api_key="test-key") == "pong"
    assert calls["n"] == 3
