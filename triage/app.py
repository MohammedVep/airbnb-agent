"""FastAPI app for the triage agent.

    uvicorn triage.app:app --reload
    curl -X POST localhost:8000/triage -H 'content-type: application/json' \
         -d '{"booking_id": "HM4K7Q2XZP", "message": "What is my check-in code?"}'

Loads the bookings CSV and the danger model once at startup. If the danger model can't load,
the app does not start: no message is answered without the safety check.

If OPENROUTER_MODEL and OPENROUTER_KEY are set (.env), answers are worded by that model; see llm.py.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .agent import TriageAgent
from .bookings import load_bookings
from .llm import ReplyWriter
from .safety import DangerScorer

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    bookings, conflicts = load_bookings()
    state["agent"] = TriageAgent(bookings, DangerScorer(), conflicts, ReplyWriter())
    yield
    state.clear()


app = FastAPI(title="Guest support triage agent", lifespan=lifespan)


class TriageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000, description="What the guest typed")
    booking_id: str | None = Field(None, description="Guest's booking ID; read from the message if left out")
    guest_local_time: str | None = Field(None, pattern=r"^\d{1,2}:\d{2}$",
                                         description="Guest's local time HH:MM, tightens lockout timers late at night")


@app.post("/triage")
def triage(req: TriageRequest) -> dict:
    return state["agent"].triage(req.message, req.booking_id, req.guest_local_time).to_dict()


@app.get("/health")
def health() -> dict:
    agent = state.get("agent")
    return {"ok": agent is not None, "bookings": len(agent.bookings) if agent else 0,
            "conflicting_booking_ids": sorted(agent.conflicts) if agent else [],
            "reply_model": agent.writer.model if agent and agent.writer.enabled else None}
