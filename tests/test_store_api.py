import json

import httpx
import pytest
from fastapi.testclient import TestClient

from store_api.main import app, state


@pytest.fixture
def api(monkeypatch):
    for name in ("LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    state.__init__()
    return TestClient(app)


def classify(api, text="Where is my parcel?"):
    return api.post("/ai", json={"task": "classify", "text": text})


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Where is my parcel?", "order"),
        ("I want my money back", "return"),
        ("Is the stove light?", "product"),
        ("Good morning", "other"),
    ],
)
def test_fixed_answers_work_without_a_key(api, text, category):
    assert json.loads(classify(api, text).json()["text"])["category"] == category


def test_the_ai_can_be_switched_off(api):
    api.put("/ai/mode", json={"mode": "down"})
    assert classify(api).status_code == 503


def test_a_real_model_is_used_when_configured(api, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://api.example/v1/")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    asked = []

    def post(url, **options):
        asked.append((url, options["json"]["model"]))
        body = {"choices": [{"message": {"content": "hello"}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    assert classify(api).json() == {"text": "hello"}
    assert asked == [("https://api.example/v1/chat/completions", "test-model")]


def test_unknown_queue_is_refused(api):
    body = {"message_id": "m-1", "text": "Hi", "reason": "x"}
    assert api.post("/queues/refund_now", json=body).status_code == 422
