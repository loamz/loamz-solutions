"""The example app's server: it adds the key and the signed-in customer, and passes everything else through, streamed."""

import importlib.util
import json
from pathlib import Path

import httpx
from starlette.testclient import TestClient

KEY = "lzk_" + "k" * 64


def load():
    path = Path(__file__).parent.parent / "examples" / "chat_app" / "server.py"
    spec = importlib.util.spec_from_file_location("chat_app_server", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def app_with_fake_loamz():
    seen = []

    def loamz(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        events = [
            {"type": "RUN_STARTED", "threadId": "t", "runId": "r"},
            {"type": "RUN_FINISHED", "threadId": "t", "runId": "r"},
        ]
        body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)

        async def streamed():
            yield body.encode()

        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=streamed()
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(loamz))
    app = load().make_app("https://agents.example.com", "dep_1", KEY, client)
    return TestClient(app), seen


RUN = {"threadId": "t", "runId": "r", "messages": [{"id": "m", "role": "user", "content": "hi"}]}


def test_the_key_and_the_signed_in_customer_are_added_and_the_answer_streams_back():
    browser, seen = app_with_fake_loamz()
    browser.post("/demo/sign-in?user=ann")
    answer = browser.post("/agent", json={**RUN, "forwardedProps": {"user": "someone-else"}})
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("text/event-stream")
    assert "RUN_FINISHED" in answer.text
    (sent,) = seen
    assert str(sent.url) == "https://agents.example.com/api/v1/ag-ui/dep_1"
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    # The customer is who signed in, whatever the body says.
    assert sent.headers["loamz-user"] == "ann"
    assert json.loads(sent.content)["messages"][0]["content"] == "hi"
    assert KEY not in answer.text and KEY not in str(answer.headers)


def test_nobody_signed_in_reaches_nothing_and_stopping_goes_to_the_stop_route():
    browser, seen = app_with_fake_loamz()
    assert browser.post("/agent", json=RUN, headers={"loamz-user": "ann"}).status_code == 401
    assert seen == []
    browser.post("/demo/sign-in?user=bo")
    browser.post("/agent/stop", json={"threadId": "t"})
    (sent,) = seen
    assert str(sent.url).endswith("/api/v1/ag-ui/dep_1/stop")
    assert sent.headers["loamz-user"] == "bo"
