"""Route every message in a CSV and write the sorted queue + a markdown report.

    python3 -m escalation [messages.csv] [--charges charges.csv] [--out output/]
"""
import argparse
import csv
import os
from collections import Counter

from .engine import load_charge_lookup, load_messages, route, sort_key
from . import rules as R

DEFAULT_INPUT = "data/guest_support_messages_2026-10-19_to_2026-11-16.csv"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("messages", nargs="?", default=DEFAULT_INPUT)
    ap.add_argument("--charges", help="optional payments lookup CSV: booking_id,charge_status,amount_usd,days_waiting")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()

    lookup = load_charge_lookup(args.charges) if args.charges else None
    msgs = load_messages(args.messages)
    routed = sorted(((m, route(m, lookup)) for m in msgs), key=sort_key)
    os.makedirs(args.out, exist_ok=True)

    # ---- CSV -------------------------------------------------------------- #
    csv_path = os.path.join(args.out, "routed_messages.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "message_id", "received_at", "priority", "sla_minutes", "destination", "queue",
                    "rule", "primary_intent", "secondary_intents", "flags", "charge_status", "amount_usd",
                    "days_waiting", "auto_escalate_after_min", "reason", "guest_safety_note",
                    "listing_city", "language", "subject", "message_body"])
        for i, (m, d) in enumerate(routed, 1):
            c = d.charge
            w.writerow([i, d.message_id, m["received_at"], d.priority, d.sla_minutes, d.destination, d.queue_name,
                        d.rule, d.primary_intent, ";".join(d.secondary_intents), ";".join(d.flags),
                        c.status if c else "", "" if not c or c.amount_usd is None else f"{c.amount_usd:.2f}",
                        "" if not c or c.days_waiting is None else c.days_waiting,
                        d.auto_escalate_after_min or "", d.reason, d.guest_safety_note,
                        m["listing_city"], m["language"], m["subject"], m["message_body"]])

    # ---- Markdown report ------------------------------------------------- #
    md = ["# Routing report", "",
          f"Source: `{args.messages}` - {len(msgs)} messages, sorted by priority, then oldest first.", ""]
    by_dest = Counter(d.destination for _, d in routed)
    md += ["## Summary", "", "| Destination | Messages |", "|---|---|",
           f"| Human | {by_dest['human']} |", f"| CS agent | {by_dest['cs_agent']} |", ""]
    md += ["| Priority | First response SLA | Messages |", "|---|---|---|"]
    by_p = Counter(d.priority for _, d in routed)
    for p, mins in R.PRIORITY_SLA_MINUTES.items():
        md.append(f"| {p} | {mins} min | {by_p[p]} |")
    md += ["", "| Queue | Messages |", "|---|---|"]
    by_q = Counter(d.queue_name for _, d in routed)
    for key, (_, name) in R.QUEUES.items():
        if by_q[name]:
            md.append(f"| {name} | {by_q[name]} |")
    md += ["", "## Sorted queue", "",
           "| # | Msg | Priority | Route to | Rule | Why | Other intents / flags | Message |",
           "|---|---|---|---|---|---|---|---|"]
    for i, (m, d) in enumerate(routed, 1):
        extra = ", ".join(d.secondary_intents + d.flags) or "-"
        body = m["message_body"].replace("|", "/")
        body = body if len(body) <= 110 else body[:107] + "..."
        md.append(f"| {i} | {d.message_id} | **{d.priority}** | {d.queue_name} | {d.rule} | {d.reason} | {extra} | {body} |")
    md_path = os.path.join(args.out, "routing_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    for i, (m, d) in enumerate(routed, 1):
        print(f"{i:>2} {d.message_id} {d.priority} {d.destination:<8} {d.queue_name:<34} {d.reason}")
    print(f"\nWrote {csv_path} and {md_path}")


if __name__ == "__main__":
    main()
