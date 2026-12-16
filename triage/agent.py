"""Triage agent: answer a guest message itself, or escalate it.

Order of checks for every message (first match wins):

  1. Safety, keyword rules   escalation rules R1/R2 (life safety, possible hazard)   -> HUMAN Trust & Safety
  2. Safety, danger score    embedding score >= DANGER_SCORE_CUTOFF (0.61)           -> HUMAN Trust & Safety
  3. Other escalation rules  R3 refund/charge -> HUMAN Payments; R4 lockout, R6 Wi-Fi -> CS agent
  4. Auto-answer             only when every question in the message is one of:
                               - host response status
                               - check-in code
                               - check-in date and time
                               - check-out date and time
                               - booking ID
                             and the booking is found. Anything else            -> CS agent (R5 / R7 queue)

Safety always runs before anything is answered or routed. A danger score in the review band
(0.51 to < 0.61) does not stop an answer, but the result is marked needs_human_review.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone

from escalation import rules as R
from escalation.engine import route

BOOKING_ID_RE = re.compile(r"\bHM[A-Z0-9]{8}\b", re.IGNORECASE)

# --------------------------------------------------------------------------- #
# What the agent may answer on its own
# --------------------------------------------------------------------------- #
_WHEN = r"(?:what time|when|time|date|day|hour|wann|cu[aá]ndo|quand|hora|heure|horario|uhrzeit)"
ANSWERABLE_TOPICS = {
    "checkin_code": [
        r"(?<!confirmation )(?<!reservation )(?<!booking )\bcodes?\b(?! (?:doesn|does not|isn|won|is wrong))",
        r"\bpin\b", r"c[oó]digo", r"\bcode d'acc[eè]s\b",
    ],
    "check_in": [
        rf"{_WHEN}\b.*\bcheck[\s-]?in\b", rf"\bcheck[\s-]?in\b.*\b{_WHEN}",
        r"when can (?:i|we) (?:arrive|get in|come)", r"\bentrada\b", r"\barriv[ée]e\b",
    ],
    "check_out": [
        rf"{_WHEN}\b.*\bcheck[\s-]?out\b", rf"\bcheck[\s-]?out\b.*\b{_WHEN}",
        r"when (?:do|must|should|have) (?:i|we) (?:to )?(?:leave|be out)", r"\bsalida\b", r"\bd[ée]part\b",
    ],
    "booking_id": [
        r"booking (?:id|number|reference|ref|code)", r"reservation (?:id|number|code|reference)",
        r"confirmation (?:code|number)", r"(?:n[uú]mero|c[oó]digo) de (?:reserva|confirmaci[oó]n)",
    ],
    "host_status": [
        r"\bhost\b.*\b(?:respon|repl|answer|reach|availab|active|get back|online)",
        r"\b(?:respon|repl|answer|reach|availab)\w*\b.*\bhost\b", r"anfitri[oóaã]",
    ],
}

# The agent never answers these itself, even when an answerable topic is also asked.
OTHER_REQUEST_PATTERNS = [
    r"\blate\b", r"\bearly\b", r"\bearlier\b", r"\blater\b", r"extend", r"extra night", r"another night",
    r"luggage", r"\bbags?\b", r"maletas", r"\bmalas\b", r"keys? (?:go|be left|drop)", r"leave the keys?",
    r"towels?", r"strip", r"\bpark", r"\bpets?\b", r"\bdogs?\b", r"cancel", r"\bchange\b", r"modify",
    r"\bmove\b", r"discount", r"\bcharge", r"\bpay", r"\bmoney\b", r"wi-?fi", r"internet", r"password",
    r"\bclean", r"\bbroken\b", r"\bnot working\b", r"(?:doesn'?t|does not|didn'?t|won'?t) work",
    r"complain", r"\breview\b", r"guests?\b.*\bextra\b", r"\bparty\b",
]

# Sentence starts that make a sentence a question or a request.
_REQUEST_START = re.compile(
    r"^(?:hi|hey|hello|hola|ol[aá]|bonjour|hallo)?[ ,!]*"
    r"(?:can|could|would|will|what|what's|whats|when|where|how|is|are|do|does|did|please|pls|"
    r"i need|we need|i want|we want|i'd like|we'd like|send|tell|give|share|remind|any|which|who|why|"
    r"qu[eé]|cu[aá]l|cu[aá]ndo|d[oó]nde|c[oó]mo|puedo|podemos|pueden|quel|quelle|quand|o[uù]|"
    r"pouvez|wann|wo|wie|was|k[oö]nnen)\b",
    re.IGNORECASE,
)
_GREETING_ONLY = re.compile(
    r"^(?:hi|hey|hello|hola|ol[aá]|bonjour|hallo|thanks?|thank you|thx|cheers|gracias|obrigad[oa]|merci|danke|"
    r"ok|okay|great|perfect|cool|good (?:morning|afternoon|evening))\b[\w ,!']*$",
    re.IGNORECASE,
)

# Escalation-rule intents that the agent may answer (the rest always go to a person).
ANSWERABLE_ENGINE_INTENTS = {"check_in", "check_out"}

HOST_STATUS_TEXT = {
    "responsive": "Your host is responsive and usually replies quickly.",
    "slow": "Your host can be slow to reply. If you need something urgently, message us here and our support team will help.",
    "no_response": "Your host hasn't been responding to messages. If you need help, message us here and our support team will step in.",
}


def _any(patterns, text):
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!¿¡])\s+|\n+", text.strip())
    return [p.strip(" \t-") for p in parts if p.strip(" \t-")]


def find_topics(text: str) -> list[str]:
    return [t for t, pats in ANSWERABLE_TOPICS.items() if _any(pats, text)]


def unanswered_requests(text: str) -> list[str]:
    """Sentences that ask for something, but not for anything the agent may answer."""
    out = []
    for s in _sentences(text):
        if _GREETING_ONLY.match(s.rstrip(".!?")):
            continue
        is_request = "?" in s or _REQUEST_START.match(s)
        if is_request and not find_topics(s):
            out.append(s)
    return out


def _fmt_date(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B %Y')}"


# --------------------------------------------------------------------------- #
# Result
# --------------------------------------------------------------------------- #
@dataclass
class Safety:
    danger_score: float
    closest_danger_example: str
    danger_status: str              # danger | review | clear
    keyword_rule: str | None        # R1 / R2 rule name when the keyword rules matched, else None


@dataclass
class TriageResult:
    action: str                     # answer | escalate | ask_booking_id
    handled_by: str                 # agent | cs_agent | human
    reply: str                      # what the guest sees
    queue: str | None = None
    priority: str | None = None
    sla_minutes: int | None = None
    rule: str = ""
    reason: str = ""
    booking_id: str | None = None
    answered_topics: list[str] = field(default_factory=list)
    detected_intents: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    needs_human_review: bool = False
    booking_source: str = "none"     # supabase | csv | csv_backup (Supabase failed) | none
    booking_note: str | None = None  # why the CSV backup was used
    reply_source: str = "template"  # template | model (OPENROUTER_MODEL wrote the wording)
    model_note: str | None = None   # why the model's wording wasn't used, when it was tried
    safety: Safety | None = None

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- #
# Agent
# --------------------------------------------------------------------------- #
class TriageAgent:
    def __init__(self, store, scorer, writer=None):
        self.store = store    # BookingStore: Supabase per lookup, CSV backup
        self.scorer = scorer  # anything with .score(text) -> (score, example_id, status)
        self.writer = writer  # optional ReplyWriter: words answers with the OpenRouter model

    def triage(self, message: str, booking_id: str | None = None,
               guest_local_time: str | None = None) -> TriageResult:
        message = message.strip()
        if not booking_id:
            m = BOOKING_ID_RE.search(message)
            booking_id = m.group(0) if m else None
        booking_id = booking_id.strip().upper() if booking_id else None
        lookup = self.store.get(booking_id)
        booking = lookup.booking

        msg = {
            "message_id": "LIVE",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "booking_id": booking_id or "",
            "subject": "",
            "message_body": message,
            "listing_country": (booking or {}).get("listing_country", ""),
            "guest_local_time": guest_local_time or "",
        }
        decision = route(msg)

        # ---- 1 + 2. Safety first: nothing is answered or routed before this ------------- #
        score, example_id, status = self.scorer.score(message)
        keyword_rule = decision.rule if decision.queue in ("TS_EMERGENCY", "TS_URGENT") else None
        safety = Safety(score, example_id, status or "clear", keyword_rule)
        base = dict(booking_id=booking_id, detected_intents=[decision.primary_intent] + decision.secondary_intents,
                    flags=decision.flags, safety=safety, booking_source=lookup.source, booking_note=lookup.note)

        emergency_no = R.EMERGENCY_NUMBERS.get(msg["listing_country"], "your local emergency number")
        if keyword_rule:
            return self._escalate(decision.queue, decision.priority, decision.rule, decision.reason,
                                  self._safety_reply(decision.primary_intent, emergency_no), **base)
        if status == "danger":
            return self._escalate(
                "TS_URGENT", "P1", "Danger score",
                f"danger score {score} >= cutoff {R.DANGER_SCORE_CUTOFF} (closest example {example_id})",
                self._safety_reply("danger_score", emergency_no), **base)
        # A lockout that also reads close to a danger example (review band) goes to a person now, not
        # the CS lockout desk: calm lockouts ("no rush, we're sitting on the steps", MSG-097) score just
        # under the cutoff, and a guest stuck outside can turn into a safety case.
        if status == "review" and decision.queue == "CS_ACCESS":
            return self._escalate(
                "TS_URGENT", "P1", "Danger review band + lockout",
                f"guest locked out and danger score {score} in the review band (closest example {example_id})",
                self._safety_reply("danger_score", emergency_no), **base)

        # ---- 3. Rules that always go to a person ---------------------------------------- #
        engine_intents = set(base["detected_intents"]) - {"other"}
        if decision.destination == "human" or decision.queue in ("CS_ACCESS", "CS_WIFI"):
            return self._escalate(decision.queue, decision.priority, decision.rule, decision.reason,
                                  self._handoff_reply(decision.destination), **base)

        # ---- 4. Can the agent answer it on its own? ------------------------------------- #
        topics = find_topics(message)
        blockers = []
        if not topics:
            blockers.append("no question the agent is allowed to answer")
        if engine_intents - ANSWERABLE_ENGINE_INTENTS:
            blockers.append(f"also about: {', '.join(sorted(engine_intents - ANSWERABLE_ENGINE_INTENTS))}")
        if _any(OTHER_REQUEST_PATTERNS, message):
            blockers.append("asks for something beyond the booking details")
        leftovers = unanswered_requests(message)
        if leftovers:
            blockers.append(f"unanswered question: {leftovers[0]!r}")
        if "host_unreachable" in decision.flags:
            blockers.append("guest cannot reach the host")

        if blockers:
            return self._escalate(decision.queue, decision.priority, decision.rule, "; ".join(blockers),
                                  self._handoff_reply("cs_agent"), **base)

        if lookup.conflict:
            return self._escalate(decision.queue, decision.priority, decision.rule,
                                  f"booking {booking_id} has conflicting records in the bookings table",
                                  self._handoff_reply("cs_agent"), **base)
        if not booking:
            reply = ("I can help with that. Please send your booking ID (it starts with HM, for example "
                     "HM4K7Q2XZP) so I can look up your reservation.")
            if booking_id:
                reply = (f"I couldn't find a booking with the ID {booking_id}. Please check it and send it "
                         "again (it starts with HM and has 10 characters).")
            if lookup.source == "csv_backup":
                return self._escalate(decision.queue, decision.priority, decision.rule,
                                      f"booking not found in the CSV backup and Supabase failed ({lookup.note})",
                                      self._handoff_reply("cs_agent"), **base)
            return TriageResult("ask_booking_id", "agent", reply, rule="Booking lookup",
                                reason="booking ID missing" if not booking_id else "booking ID not found",
                                answered_topics=[], needs_human_review=status == "review", **base)

        lines, missing = self._answer_lines(topics, booking)
        if missing:
            return self._escalate(decision.queue, decision.priority, decision.rule,
                                  f"booking has no {', '.join(missing)} on file", self._handoff_reply("cs_agent"),
                                  **base)
        reply, source, note = "\n".join(lines), "template", None
        if self.writer is not None and self.writer.enabled:
            worded = self.writer.rewrite(message, reply)
            if worded:
                reply, source = worded, "model"
            else:
                note = self.writer.last_error
        why = ["danger score in review band"] if status == "review" else []
        if lookup.source == "csv_backup":
            why.append("answered from the CSV backup because Supabase failed; details may be out of date")
        return TriageResult(
            "answer", "agent", reply, rule="Auto-answer",
            reason="booking details question" + (f" ({'; '.join(why)})" if why else ""),
            answered_topics=topics, needs_human_review=bool(why), reply_source=source,
            model_note=note, **base)

    # ------------------------------------------------------------------------- #
    @staticmethod
    def _answer_lines(topics, b) -> tuple[list[str], list[str]]:
        lines, missing = [], []
        city = b.get("listing_city") or "the listing"
        for t in topics:
            if t == "checkin_code":
                if b["checkin_code"]:
                    lines.append(f"Your check-in code is {b['checkin_code']}.")
                else:
                    missing.append("check-in code")
            elif t == "check_in":
                if b["check_in_date"] and b["check_in_time"]:
                    lines.append(f"Check-in is on {_fmt_date(b['check_in_date'])}, from {b['check_in_time']} "
                                 f"({city} local time).")
                else:
                    missing.append("check-in date/time")
            elif t == "check_out":
                if b["check_out_date"] and b["check_out_time"]:
                    lines.append(f"Check-out is on {_fmt_date(b['check_out_date'])}, by {b['check_out_time']} "
                                 f"({city} local time).")
                else:
                    missing.append("check-out date/time")
            elif t == "booking_id":
                lines.append(f"Your booking ID is {b['booking_id']}.")
            elif t == "host_status":
                text = HOST_STATUS_TEXT.get(b["host_response_status"])
                if text:
                    lines.append(text)
                else:
                    missing.append("host response status")
        return lines, missing

    @staticmethod
    def _safety_reply(intent: str, emergency_no: str) -> str:
        first = {
            "gas_or_fire": f"Please leave the property now and don't use light switches or flames. Call {emergency_no}.",
            "medical_emergency": f"Please call {emergency_no} now.",
            "safety_concern": f"If it gets worse or anyone is hurt, call {emergency_no}.",
        }.get(intent, f"If you are in danger or anyone is hurt, call {emergency_no} now.")
        return f"{first} A member of our safety team is being connected to you now. Please keep this chat open."

    @staticmethod
    def _handoff_reply(destination: str) -> str:
        if destination == "human":
            return "Thanks for your message. I've passed it to a specialist on our team, who will reply here shortly."
        return "Thanks for your message. I've passed it to our support team, who will reply here shortly."

    @staticmethod
    def _escalate(queue, priority, rule, reason, reply, **base) -> TriageResult:
        destination, _ = R.QUEUES[queue]
        return TriageResult(
            "escalate", destination, reply, queue=R.QUEUES[queue][1], priority=priority,
            sla_minutes=R.PRIORITY_SLA_MINUTES[priority], rule=rule, reason=reason,
            needs_human_review=True, **base)
