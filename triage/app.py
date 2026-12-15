"""FastAPI app for the triage agent.

    uvicorn triage.app:app --reload
    curl -X POST localhost:8000/triage -H 'content-type: application/json' \
         -d '{"booking_id": "HM4K7Q2XZP", "message": "What is my check-in code?"}'

Loads the danger model once at startup. Bookings are read from Supabase on every request
(CSV backup when Supabase fails); see bookings.py. If the danger model can't load,
the app does not start: no message is answered without the safety check.

If OPENROUTER_MODEL and OPENROUTER_KEY are set (.env), answers are worded by that model; see llm.py.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .agent import TriageAgent
from .bookings import BookingStore
from .llm import ReplyWriter, load_dotenv
from .safety import DangerScorer

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv()
    state["agent"] = TriageAgent(BookingStore.from_env(), DangerScorer(), ReplyWriter())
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
    if agent is None:
        return {"ok": False}
    store = agent.store
    return {"ok": True,
            "bookings_backend": store.backend,
            "supabase_error": store.supabase.ping() if store.supabase else None,
            "csv_backup_bookings": len(store.csv_bookings),
            "csv_conflicting_booking_ids": sorted(store.csv_conflicts),
            "reply_model": agent.writer.model if agent.writer.enabled else None}
