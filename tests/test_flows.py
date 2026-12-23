"""Call the real workflows and look at what they wrote in the simulated store."""

import time

import httpx
import pytest

pytestmark = pytest.mark.flows

N8N = "http://127.0.0.1:5680/webhook"
API = "http://127.0.0.1:8803"
RETURN = "I want to return my boots"


@pytest.fixture(scope="module", autouse=True)
def ready():
    """n8n reports ready a few seconds before its webhooks exist, so ask a webhook."""
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if httpx.post(f"{N8N}/triage", json={}, timeout=5).status_code == 400:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    pytest.fail("n8n is not ready. Were the workflows imported?")


@pytest.fixture(autouse=True)
def clean():
    httpx.delete(f"{API}/state").raise_for_status()
    yield
    httpx.delete(f"{API}/state")


def set_ai(mode):
    httpx.put(f"{API}/ai/mode", json={"mode": mode}).raise_for_status()


def state():
    return httpx.get(f"{API}/state").json()


def triage(text, message_id="m-1"):
    return httpx.post(f"{N8N}/triage", json={"message_id": message_id, "text": text}, timeout=30)


def alerts(count=1):
    """Alerts arrive after the answer, so wait for them for a moment."""
    deadline = time.monotonic() + 15
    while len(state()["alerts"]) < count and time.monotonic() < deadline:
        time.sleep(0.3)
    return state()["alerts"]


@pytest.mark.parametrize(
    ("text", "queue"),
    [
        (RETURN, "return"),
        ("Where is my parcel?", "order"),
        ("Is the tent waterproof?", "product"),
        ("Good morning, 'quotes' and \"more\" \n {{ $json }}", "other"),
    ],
)
def test_a_message_goes_to_its_queue(text, queue):
    assert triage(text).json() == {"queue": queue, "reason": "accepted"}
    assert state()["queued"]["m-1"] == {
        "queue": queue,
        "message_id": "m-1",
        "text": text,
        "reason": "accepted",
    }


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        ("not_json", "not_json"),
        ("unknown_category", "unknown_category"),
        ("invented_evidence", "evidence_not_in_message"),
        ("extra_field", "wrong_format"),
        ("down", "ai_unavailable"),
    ],
)
def test_a_bad_ai_answer_goes_to_a_person(mode, reason):
    set_ai(mode)
    assert triage(RETURN).json() == {"queue": "human_review", "reason": reason}
    assert state()["queued"]["m-1"]["text"] == RETURN


@pytest.mark.parametrize(
    "body", [{}, {"message_id": "m-1"}, {"message_id": "m-1", "text": " "}, {"text": "Hi"}]
)
def test_an_invalid_message_is_refused(body):
    assert httpx.post(f"{N8N}/triage", json=body, timeout=30).status_code == 400
    assert state()["queued"] == {}


def test_the_same_message_twice_is_one_task():
    triage(RETURN)
    triage(RETURN)
    assert len(state()["queued"]) == 1


def summary():
    httpx.post(f"{N8N}/weekly-summary", timeout=30).raise_for_status()
    [report] = state()["reports"]
    return report


def test_the_weekly_figures_are_right():
    report = summary()
    assert report["figures"] == {
        "orders": 6,
        "orders_last_week": 4,
        "revenue": "$855.00",
        "revenue_last_week": "$471.00",
        "change": "81.5%",
        "top_category": "tents",
        "top_category_revenue": "$428.00",
    }
    assert "$855.00" in report["comment"]


@pytest.mark.parametrize(
    ("mode", "check"),
    [("invented_number", "number_not_in_figures"), ("down", "ai_unavailable")],
)
def test_the_report_goes_out_without_a_bad_comment(mode, check):
    set_ai(mode)
    report = summary()
    assert report["comment"] is None
    assert report["comment_check"] == check
    assert report["figures"]["revenue"] == "$855.00"


def test_a_failed_workflow_sends_an_alert():
    httpx.post(f"{N8N}/fail", timeout=30)
    [alert] = alerts()
    assert (alert["workflow"], alert["node"]) == ("4. Fail on purpose", "Break")
    assert "Failed on purpose" in alert["message"]
