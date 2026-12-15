"""Booking lookup by booking_id: live from Supabase, with the bookings CSV as a backup.

Supabase (SUPABASE_URL, SUPABASE_KEY, optional SUPABASE_BOOKINGS_TABLE, default "bookings") is queried
on every lookup, so a changed door code is used on the next message. The CSV is used only when
Supabase is not configured or can't be reached; a booking Supabase says doesn't exist is not looked up
in the CSV. Use a SECRET key (sb_secret_... or the service_role key), server-side only: the table holds
door codes and must not be readable with the public key. See supabase/bookings.sql.

Every value is returned as text, so codes such as "0614" keep their leading zero.
"""
from __future__ import annotations

import csv
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import warnings
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BOOKINGS_CSV = os.path.join(ROOT, "Mock Supabase bookings table for the 50-message sample.csv")
DEFAULT_TABLE = "bookings"
SUPABASE_TIMEOUT_SECONDS = 5
BOOKING_ID_FORMAT = re.compile(r"^HM[A-Z0-9]{8}$")

REQUIRED_COLUMNS = {
    "booking_id", "check_in_date", "check_in_time", "check_out_date", "check_out_time",
    "checkin_code", "host_response_status", "listing_city", "listing_country",
}


@dataclass
class Lookup:
    booking: dict | None
    conflict: bool          # booking_id has more than one row with different details
    source: str             # supabase | csv | csv_backup (Supabase failed) | none
    note: str | None = None  # why the backup was used


def _clean(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        v = "" if v is None else str(v).strip()
        if k.endswith("_time") and re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", v):
            v = v[:-3]  # Postgres time "15:00:00" -> "15:00"
        out[k] = v
    return out


def load_bookings(path: str | None = None) -> tuple[dict[str, dict], set[str]]:
    """Read the CSV. Return (bookings by ID, IDs that appear more than once with different details)."""
    path = path or os.environ.get("BOOKINGS_CSV") or DEFAULT_BOOKINGS_CSV
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path}: missing column(s) {', '.join(sorted(missing))}")
        bookings, conflicts = {}, set()
        for r in reader:
            row = _clean(r)
            bid = row["booking_id"].upper()
            if bid in bookings and bookings[bid] != row:
                conflicts.add(bid)
            bookings.setdefault(bid, row)
    return bookings, conflicts


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class SupabaseError(Exception):
    pass


class SupabaseBookings:
    """Reads the bookings table through Supabase's REST API (PostgREST)."""

    def __init__(self, url: str, key: str, table: str = DEFAULT_TABLE):
        self.url, self.key, self.table = url.rstrip("/"), key, table

    def _headers(self) -> dict:
        h = {"apikey": self.key, "Accept": "application/json"}
        if self.key.count(".") == 2:  # legacy JWT keys (anon / service_role) also go in Authorization
            h["Authorization"] = f"Bearer {self.key}"
        return h

    def _get(self, query: str) -> list[dict]:
        req = urllib.request.Request(f"{self.url}/rest/v1/{urllib.parse.quote(self.table)}?{query}",
                                     headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=SUPABASE_TIMEOUT_SECONDS, context=_ssl_context()) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read(2000)).get("message")
            except (ValueError, AttributeError):
                msg = None
            raise SupabaseError(f"Supabase HTTP {e.code}: {msg or e.reason}") from None
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            raise SupabaseError(f"Supabase request failed: {e}") from None

    def rows_for(self, booking_id: str) -> list[dict]:
        return self._get(urllib.parse.urlencode({"booking_id": f"eq.{booking_id}", "select": "*"}))

    def ping(self) -> str | None:
        """None if the table can be read, else the error."""
        try:
            self._get("select=booking_id&limit=1")
            return None
        except SupabaseError as e:
            return str(e)


class BookingStore:
    def __init__(self, supabase: SupabaseBookings | None = None, csv_path: str | None = None):
        self.supabase = supabase
        try:
            self.csv_bookings, self.csv_conflicts = load_bookings(csv_path)
        except FileNotFoundError:
            if supabase is None:
                raise SystemExit("No bookings source: set SUPABASE_URL and SUPABASE_KEY, or BOOKINGS_CSV.")
            self.csv_bookings, self.csv_conflicts = {}, set()

    @classmethod
    def from_env(cls) -> "BookingStore":
        url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
        if key and key.startswith("sb_publishable_"):
            warnings.warn("SUPABASE_KEY is a publishable key. With RLS on (supabase/bookings.sql) it can't read "
                          "bookings; use a secret key (sb_secret_...) server-side. Never open the table to anon.")
        sb = SupabaseBookings(url, key, os.environ.get("SUPABASE_BOOKINGS_TABLE", DEFAULT_TABLE)) if url and key else None
        return cls(sb, os.environ.get("BOOKINGS_CSV"))

    @property
    def backend(self) -> str:
        return "supabase" if self.supabase else "csv"

    def get(self, booking_id: str | None) -> Lookup:
        if not booking_id or not BOOKING_ID_FORMAT.match(booking_id):
            return Lookup(None, False, "none")
        note = None
        if self.supabase:
            try:
                rows = [_clean(r) for r in self.supabase.rows_for(booking_id)]
                distinct = {json.dumps(r, sort_keys=True) for r in rows}
                return Lookup(rows[0] if rows else None, len(distinct) > 1, "supabase")
            except SupabaseError as e:
                note = str(e)
        return Lookup(self.csv_bookings.get(booking_id), booking_id in self.csv_conflicts,
                      "csv_backup" if self.supabase else "csv", note)
