"""Simulated store system. Workflows read sales here and write queues, reports and alerts."""

from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from store_api import ai

app = FastAPI(title="Larkfield store API (simulated)")

Queue = Literal["order", "return", "product", "other", "human_review"]
Mode = Literal[
    "normal",
    "down",
    "not_json",
    "unknown_category",
    "invented_evidence",
    "extra_field",
    "invented_number",
]

# category, cents
THIS_WEEK = [
    ("tents", 18900),
    ("boots", 14500),
    ("stoves", 4800),
    ("boots", 14500),
    ("tents", 23900),
    ("clothing", 8900),
]
LAST_WEEK = [("boots", 14500), ("tents", 18900), ("clothing", 8900), ("stoves", 4800)]


class State:
    def __init__(self) -> None:
        self.mode: Mode = "normal"
        self.queued: dict[str, dict] = {}
        self.reports: list[dict] = []
        self.alerts: list[dict] = []


state = State()


class AiRequest(BaseModel):
    task: Literal["classify", "comment"]
    text: Annotated[str, Field(min_length=1, max_length=5000)]


class ModeChange(BaseModel):
    mode: Mode


class QueuedMessage(BaseModel):
    message_id: str
    text: str
    reason: str


class Report(BaseModel):
    figures: dict
    comment: str | None
    comment_check: str


class Alert(BaseModel):
    workflow: str
    node: str
    message: str
    execution_id: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ai")
def ask(request: AiRequest) -> dict:
    """The key of a real model stays here, so n8n never holds it."""
    try:
        return {"text": ai.answer(request.task, request.text, state.mode)}
    except ai.Unavailable as error:
        raise HTTPException(503, "AI unavailable") from error


@app.get("/sales")
def sales() -> dict:
    return {
        name: [{"category": category, "total_cents": cents} for category, cents in orders]
        for name, orders in {"this_week": THIS_WEEK, "last_week": LAST_WEEK}.items()
    }


@app.post("/queues/{queue}")
def add_to_queue(queue: Queue, message: QueuedMessage) -> dict:
    """Keyed by message, so the same webhook sent twice does not create two tasks."""
    state.queued[message.message_id] = {"queue": queue} | message.model_dump()
    return {"queue": queue}


@app.post("/reports")
def add_report(report: Report) -> dict:
    state.reports.append(report.model_dump())
    return report.model_dump()


@app.post("/alerts")
def add_alert(alert: Alert) -> dict:
    state.alerts.append(alert.model_dump())
    return {"status": "received"}


@app.get("/state")
def read_state() -> dict:
    """Everything the workflows wrote, for the tests and for a curious reader."""
    return vars(state)


@app.put("/ai/mode")
def change_mode(change: ModeChange) -> dict:
    """Make the AI fail in a chosen way."""
    state.mode = change.mode
    return {"mode": state.mode}


@app.delete("/state")
def reset() -> dict:
    state.__init__()
    return vars(state)
