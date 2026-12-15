"""Type guest messages and see what the triage agent does with them.

Start the API first (uvicorn triage.app:app), then:

    python3 -m triage.chat [--url http://127.0.0.1:8000/triage] [--booking HM4K7Q2XZP]
"""
import argparse
import json
import urllib.error
import urllib.request


def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000/triage")
    ap.add_argument("--booking", help="booking ID to send with every message")
    args = ap.parse_args()
    booking = args.booking or input("Booking ID (Enter to skip): ").strip() or None
    print("Type a guest message (Ctrl-D or 'quit' to stop).\n")
    while True:
        try:
            text = input("guest> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in {"quit", "exit"}:
            break
        if not text:
            continue
        try:
            r = post(args.url, {"message": text, "booking_id": booking})
        except urllib.error.URLError as e:
            print(f"  ! could not reach {args.url}: {e}\n")
            continue
        s = r["safety"]
        print(f"agent> {r['reply']}")
        where = f"{r['handled_by']}" + (f" / {r['queue']} {r['priority']}" if r["queue"] else "")
        print(f"  [{r['action']} -> {where} | {r['rule']}: {r['reason']} | "
              f"danger {s['danger_score']} {s['danger_status']} | reply: {r['reply_source']}"
              + (f" ({r['model_note']})" if r.get("model_note") else "")
              + (" | needs human review" if r["needs_human_review"] and r["action"] == "answer" else "") + "]\n")


if __name__ == "__main__":
    main()
