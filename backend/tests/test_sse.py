import json

from app.services.sse import sse_event


def test_sse_event_preserves_chinese() -> None:
    event = sse_event("token", {"content": "你好"})

    assert event.startswith("event: token\n")
    payload = event.split("data: ", 1)[1].strip()
    assert json.loads(payload) == {"content": "你好"}
