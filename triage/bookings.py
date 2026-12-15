"""Load the mock Supabase bookings table (CSV) and look bookings up by booking_id.

Every column is kept as text, so codes such as "0614" keep their leading zero.
"""
from __future__ import annotations

import csv
import os

DEFAULT_BOOKINGS_CSV = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "Mock Supabase bookings table for the 50-message sample.csv",
)

REQUIRED_COLUMNS = {
    "booking_id", "check_in_date", "check_in_time", "check_out_date", "check_out_time",
    "checkin_code", "host_response_status", "listing_city", "listing_country",
}


def load_bookings(path: str | None = None) -> tuple[dict[str, dict], set[str]]:
    """Return (bookings by ID, IDs that appear more than once with different details).

    The agent never answers from a conflicting booking: it can't tell which row is right.
    """
    path = path or os.environ.get("BOOKINGS_CSV") or DEFAULT_BOOKINGS_CSV
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path}: missing column(s) {', '.join(sorted(missing))}")
        bookings, conflicts = {}, set()
        for r in reader:
            row = {k: (v or "").strip() for k, v in r.items()}
            bid = row["booking_id"].upper()
            if bid in bookings and bookings[bid] != row:
                conflicts.add(bid)
            bookings.setdefault(bid, row)
    return bookings, conflicts
