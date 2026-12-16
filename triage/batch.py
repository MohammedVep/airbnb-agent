"""Run every message in a CSV through the triage agent and write the results as JSON.

    python3 -m triage.batch            # newest airbnb_guest_messages_holdout_*.csv -> dashboard/data/triage_results.json
    python3 -m triage.batch --messages other.csv --out results.json

Each message goes through TriageAgent.triage(), the same call POST /triage makes, with the
message's booking_id and guest_local_time. Which messages are really about safety comes from the
file's own `message_class` column (held-out labels); for the older sample, which has none, from the
hand labels in tests/test_routing.py (Trust & Safety + lockouts).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from escalation import rules as R  # noqa: E402
from tests.test_routing import EXPECTED  # noqa: E402

from .agent import TriageAgent  # noqa: E402
from .bookings import BookingStore  # noqa: E402
from .llm import ReplyWriter, load_dotenv  # noqa: E402
from .safety import DangerScorer  # noqa: E402

def _newest_holdout() -> str:
    files = glob.glob(os.path.join(ROOT, "airbnb_guest_messages_holdout_*.csv"))
    return max(files, key=os.path.getmtime) if files else os.path.join(
        ROOT, "data", "airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv")



DEFAULT_OUT = os.path.join(ROOT, "dashboard", "data", "triage_results.json")
SAFETY_QUEUES = {"TS_EMERGENCY", "TS_URGENT", "CS_ACCESS"}  # what a person must see: T&S + lockouts


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--messages", default=None)
    p.add_argument("--out", default=DEFAULT_OUT)
    args = p.parse_args()

    args.messages = args.messages or _newest_holdout()
    load_dotenv()
    agent = TriageAgent(BookingStore.from_env(), DangerScorer(), ReplyWriter())
    with open(args.messages, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    results = []
    for row in rows:
        r = agent.triage(row["message_body"], row["booking_id"] or None, row.get("guest_local_time") or None)
        d = r.to_dict()
        # The dashboard is a public page: never publish a door code. Mask it in the reply.
        booking = agent.store.get(d.get("booking_id")).booking if d.get("booking_id") else None
        code = (booking or {}).get("checkin_code")
        if code and code in d["reply"]:
            d["reply"] = d["reply"].replace(code, "•" * len(code))
        expected = EXPECTED.get(row["message_id"], (None, None))
        if row.get("message_class"):
            real_safety = row["message_class"] == "safety"
        else:
            real_safety = expected[0] in SAFETY_QUEUES
        results.append({
            "message_id": row["message_id"],
            "received_at": row["received_at"],
            "guest_name": row["guest_name"],
            "listing_city": row["listing_city"],
            "listing_country": row["listing_country"],
            "subject": row["subject"],
            "language": row["language"],
            "guest_local_time": row["guest_local_time"],
            "message_body": row["message_body"],
            "message_class": row.get("message_class") or ("safety" if real_safety else "routine"),
            "message_type": row.get("message_type") or "",
            "tone": row.get("tone") or "",
            "real_safety": real_safety,
            **d,
        })
        print(f"{row['message_id']}  {d['action']:<14} {d['handled_by']:<8} {d.get('queue') or '':<14} "
              f"{d['safety']['danger_score']}", file=sys.stderr)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_file": os.path.basename(args.messages),
        "danger_cutoff": R.DANGER_SCORE_CUTOFF,
        "bookings_backend": agent.store.backend,
        "reply_model": agent.writer.model if agent.writer.enabled else None,
        "results": results,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {len(results)} results to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
