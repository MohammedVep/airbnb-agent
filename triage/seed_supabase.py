"""Load the bookings CSV into the Supabase bookings table (create it first with supabase/bookings.sql).

    python3 -m triage.seed_supabase [bookings.csv] [--dry-run]

Needs SUPABASE_URL and a SECRET SUPABASE_KEY in .env. Rows are upserted on booking_id, so running it
again updates existing bookings. A booking_id that appears more than once with different details is
skipped and listed: fix it in the CSV, then run again.
"""
import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from .bookings import DEFAULT_TABLE, load_bookings, _ssl_context
from .llm import load_dotenv

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--dry-run", action="store_true", help="show what would be sent, send nothing")
    args = ap.parse_args()
    load_dotenv()

    bookings, conflicts = load_bookings(args.csv)
    rows = []
    for bid, row in sorted(bookings.items()):
        if bid in conflicts:
            continue
        rows.append({k: (v if v != "" else None) for k, v in row.items()})  # empty -> NULL
    print(f"{len(rows)} bookings to upsert, {len(conflicts)} skipped (conflicting rows): "
          f"{', '.join(sorted(conflicts)) or 'none'}")
    if args.dry_run:
        return

    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not url or not key:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_KEY in .env")
    if key.startswith("sb_publishable_"):
        raise SystemExit("SUPABASE_KEY is a publishable key; use a secret key (sb_secret_...) for the agent.")
    table = os.environ.get("SUPABASE_BOOKINGS_TABLE", DEFAULT_TABLE)
    headers = {"apikey": key, "Content-Type": "application/json",
               "Prefer": "resolution=merge-duplicates,return=minimal"}
    if key.count(".") == 2:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(
        f"{url.rstrip('/')}/rest/v1/{urllib.parse.quote(table)}?on_conflict=booking_id",
        data=json.dumps(rows).encode(), method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as r:
            print(f"Upserted {len(rows)} bookings into {table} (HTTP {r.status}).")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Supabase HTTP {e.code}: {e.read(500).decode(errors='replace')}")


if __name__ == "__main__":
    main()
