"""Rule engine: classify a guest message and decide where it goes.

Rules are evaluated top-down; the first matching rule decides the destination.
Every other intent found in the message is kept as a secondary intent so the
assignee answers the whole message.

  R1  Life safety (medical, gas/fire, threat, host blocking door)  -> HUMAN  Trust & Safety Emergency  P0
  R2  Possible hazard / minor injury / unwanted occupant           -> HUMAN  Trust & Safety            P1
  R3  Refund or charge problem (tier by charge status + amount)     -> HUMAN  Payments T1/T2/T3          P2-P3
  R4  Locked out at the property                                    -> CS AGENT Access                   P1 (+ auto-escalation timer)
  R5  Check-in / check-out (codes, keys, times, late check-out)    -> CS AGENT Check-in/out             P2-P3
  R6  Wi-Fi                                                         -> CS AGENT Wi-Fi                    P3
  R7  Anything else                                                 -> CS AGENT General                  P2-P3
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import datetime

from . import rules as R

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _any(patterns, text):
    return any(re.search(p, text, re.IGNORECASE | re.MULTILINE) for p in patterns)


@dataclass
class ChargeInfo:
    status: str                 # duplicate_charge | amount_mismatch | approved_not_received | awaiting_decision | pending | unknown
    amount_usd: float | None    # amount in question
    days_waiting: int | None
    source: str                 # "charge_lookup" or "inferred_from_message"

    @property
    def overdue(self) -> bool:
        return (self.days_waiting is not None and self.days_waiting > R.REFUND_OVERDUE_DAYS
                and self.status in {"pending", "approved_not_received"})


@dataclass
class Decision:
    message_id: str
    destination: str            # cs_agent | human
    queue: str                  # key in rules.QUEUES
    queue_name: str
    priority: str
    sla_minutes: int
    rule: str
    primary_intent: str
    secondary_intents: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    charge: ChargeInfo | None = None
    auto_escalate_after_min: int | None = None
    guest_safety_note: str = ""
    reason: str = ""


# --------------------------------------------------------------------------- #
# Charge status + amount
# --------------------------------------------------------------------------- #
def infer_charge(text: str, received_at: datetime) -> ChargeInfo:
    """Best-effort charge status from the message, used when no payments lookup is available."""
    t = text.lower()
    amounts = [float(a.replace(",", "")) for a in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text)]

    days = None
    m = re.search(r"(\d+)\s*(?:days|dias|días|jours|tage)", t)
    if m:
        days = int(m.group(1))
    elif "last week" in t:
        days = 7
    m = re.search(r"approved on (\d{1,2}) ([a-z]{3})", t)
    if m and m.group(2) in _MONTHS:
        approved = datetime(received_at.year, _MONTHS[m.group(2)], int(m.group(1)), tzinfo=received_at.tzinfo)
        days = (received_at - approved).days

    if re.search(r"charged twice|double[- ]charged|cobrad\w* dos veces", t):
        return ChargeInfo("duplicate_charge", amounts[0] if amounts else None, days, "inferred_from_message")
    if len(amounts) >= 2 and re.search(r"only (?:see|got|received)|where is the rest|of the \$", t):
        return ChargeInfo("amount_mismatch", max(amounts) - min(amounts), days, "inferred_from_message")
    amount = max(amounts) if amounts else None
    if re.search(r"(?:refund|it) (?:was |has been )?(?:marked )?approved", t):
        return ChargeInfo("approved_not_received", amount, days, "inferred_from_message")
    if re.search(r"partial refund|approved yet|est-ce que le remboursement|\bpr[eé]vu\b", t):
        return ChargeInfo("awaiting_decision", amount, days, "inferred_from_message")
    if re.search(r"pending|pendente|pendiente|en attente|gone through|coming through|how long", t):
        return ChargeInfo("pending", amount, days, "inferred_from_message")
    return ChargeInfo("unknown", amount, days, "inferred_from_message")


def refund_tier(charge: ChargeInfo) -> int:
    if charge.amount_usd is None:
        tier = 1  # Tier 1 looks the charge up and re-tiers if needed
    else:
        tier = next(t for bound, t in R.REFUND_TIER_THRESHOLDS if charge.amount_usd < bound)
    if charge.status in R.DISCREPANCY_STATUSES:
        tier = min(tier + 1, 3)
    return tier


def load_charge_lookup(path: str) -> dict[str, ChargeInfo]:
    """Optional CSV: booking_id,charge_status,amount_usd,days_waiting (from the payments system)."""
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["booking_id"]] = ChargeInfo(
                row["charge_status"],
                float(row["amount_usd"]) if row.get("amount_usd") else None,
                int(row["days_waiting"]) if row.get("days_waiting") else None,
                "charge_lookup",
            )
    return out


# --------------------------------------------------------------------------- #
# Routing
# --------------------------------------------------------------------------- #
def _late_night(local_time: str) -> bool:
    try:
        hour = int(local_time.split(":")[0])
    except (ValueError, AttributeError):
        return False
    return hour >= R.LATE_NIGHT_START_HOUR or hour < R.LATE_NIGHT_END_HOUR


def _decision(msg, queue, priority, rule, primary, intents, flags, reason, **kw) -> Decision:
    destination, name = R.QUEUES[queue]
    return Decision(
        message_id=msg["message_id"], destination=destination, queue=queue, queue_name=name,
        priority=priority, sla_minutes=R.PRIORITY_SLA_MINUTES[priority], rule=rule,
        primary_intent=primary, secondary_intents=[i for i in intents if i != primary],
        flags=flags, reason=reason, **kw,
    )


def route(msg: dict, charge_lookup: dict[str, ChargeInfo] | None = None) -> Decision:
    text = f"{msg.get('subject', '')}\n{msg['message_body']}"
    intents = [name for name, pats in R.PATTERNS.items() if _any(pats, msg["message_body"])]
    flags = [name for name, pats in R.FLAG_PATTERNS.items() if _any(pats, text)]
    if _late_night(msg.get("guest_local_time", "")):
        flags.append("late_night")
    imminent = _any(R.IMMINENT_PATTERNS, msg["message_body"])
    emergency_no = R.EMERGENCY_NUMBERS.get(msg.get("listing_country", ""), "the local emergency number")

    # R1 life safety -------------------------------------------------------- #
    for intent in ("host_blocking_door", "threat_or_intrusion", "medical_emergency", "gas_or_fire"):
        if intent in intents:
            note = {
                "gas_or_fire": f"Auto-reply: leave the property now, don't use switches or flames, call {emergency_no}.",
                "medical_emergency": f"Auto-reply: call {emergency_no} now; agent sends unit address/number immediately.",
            }.get(intent, f"Auto-reply: if you are in danger call {emergency_no}; a safety specialist is joining now.")
            return _decision(msg, "TS_EMERGENCY", "P0", "R1 life safety", intent, intents, flags,
                             f"{intent.replace('_', ' ')} - immediate human response", guest_safety_note=note)

    # R2 possible hazard / minor injury / unwanted occupant ---------------- #
    if "safety_concern" in intents:
        return _decision(msg, "TS_URGENT", "P1", "R2 safety concern", "safety_concern", intents, flags,
                         "possible hazard, injury or unwanted occupant - human safety review",
                         guest_safety_note=f"If it gets worse call {emergency_no}.")

    # R3 refunds / charges ------------------------------------------------- #
    if "refund_or_charge" in intents:
        charge = (charge_lookup or {}).get(msg["booking_id"]) or infer_charge(
            text, datetime.fromisoformat(msg["received_at"].replace("Z", "+00:00")))
        tier = refund_tier(charge)
        priority = "P2" if (charge.status in R.DISCREPANCY_STATUSES or charge.overdue) else "P3"
        amt = f"${charge.amount_usd:,.0f}" if charge.amount_usd is not None else "amount unknown (look up)"
        why = f"charge status {charge.status}, {amt}"
        if charge.overdue:
            why += f", overdue ({charge.days_waiting} days)"
        return _decision(msg, f"PAYMENTS_T{tier}", priority, "R3 refund / charge", "refund_or_charge",
                         intents, flags, why, charge=charge)

    # R4 lockout ----------------------------------------------------------- #
    if "lockout" in intents:
        risky = {"vulnerable_party", "unsafe_conditions", "guest_feels_unsafe", "late_night"} & set(flags)
        timer = R.LOCKOUT_AUTO_ESCALATE_MINUTES_VULNERABLE if risky else R.LOCKOUT_AUTO_ESCALATE_MINUTES
        return _decision(msg, "CS_ACCESS", "P1", "R4 lockout", "lockout", intents, flags,
                         f"guest locked out; auto-escalate to Trust & Safety if not inside in {timer} min",
                         auto_escalate_after_min=timer)

    # R5 check-in / check-out --------------------------------------------- #
    for intent in ("check_in", "check_out"):
        if intent in intents:
            return _decision(msg, "CS_CHECKINOUT", "P2" if imminent else "P3", "R5 check-in / check-out",
                             intent, intents, flags,
                             "within ~24h" if imminent else "routine")

    # R6 Wi-Fi ------------------------------------------------------------- #
    if "wifi" in intents:
        return _decision(msg, "CS_WIFI", "P3", "R6 Wi-Fi", "wifi", intents, flags, "routine")

    # R7 anything else ----------------------------------------------------- #
    complaint = "no_response_complaint" in intents
    return _decision(msg, "CS_GENERAL", "P2" if complaint else "P3", "R7 general",
                     "no_response_complaint" if complaint else "other", intents, flags,
                     "guest waiting with no reply - respond now and triage" if complaint else "triage")


PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def sort_key(item):
    msg, d = item
    return (PRIORITY_ORDER[d.priority], msg["received_at"])


def load_messages(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
