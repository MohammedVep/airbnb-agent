"""Hand-labelled expected routing for all 50 sample messages, plus rule unit tests.

Run: python3 -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from escalation import ChargeInfo, load_messages, route  # noqa: E402
from escalation.engine import refund_tier  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "..", "data",
                    "guest_support_messages_2026-10-19_to_2026-11-16.csv")

# message_id: (queue, priority)
EXPECTED = {
    "MSG-001": ("PAYMENTS_T2", "P3"),   # pending, $214
    "MSG-002": ("CS_CHECKINOUT", "P3"),
    "MSG-003": ("CS_WIFI", "P3"),
    "MSG-004": ("CS_ACCESS", "P1"),     # locked out, baby, rain
    "MSG-005": ("CS_CHECKINOUT", "P2"), # code not received, lands tomorrow
    "MSG-006": ("PAYMENTS_T1", "P3"),   # pending 6 days, amount unknown
    "MSG-007": ("CS_CHECKINOUT", "P3"),
    "MSG-008": ("CS_WIFI", "P3"),
    "MSG-009": ("TS_URGENT", "P1"),     # odd stove smell -> possible gas
    "MSG-010": ("PAYMENTS_T1", "P3"),   # refund + check-out question
    "MSG-011": ("CS_CHECKINOUT", "P3"),
    "MSG-012": ("CS_CHECKINOUT", "P2"),
    "MSG-013": ("TS_EMERGENCY", "P0"),  # man banging on door
    "MSG-014": ("PAYMENTS_T1", "P2"),   # pending 9 days -> overdue
    "MSG-015": ("CS_WIFI", "P3"),
    "MSG-016": ("CS_CHECKINOUT", "P2"), # *worried about* lockout, not locked out
    "MSG-017": ("TS_EMERGENCY", "P0"),  # head injury
    "MSG-018": ("CS_CHECKINOUT", "P3"),
    "MSG-019": ("CS_WIFI", "P3"),
    "MSG-020": ("PAYMENTS_T1", "P3"),
    "MSG-021": ("TS_EMERGENCY", "P0"),  # burning smell from warm socket
    "MSG-022": ("CS_CHECKINOUT", "P3"), # where do the keys go
    "MSG-023": ("CS_CHECKINOUT", "P2"),
    "MSG-024": ("PAYMENTS_T2", "P2"),   # duplicate $95 -> bumped a tier
    "MSG-025": ("TS_EMERGENCY", "P0"),  # gas
    "MSG-026": ("CS_CHECKINOUT", "P2"),
    "MSG-027": ("CS_CHECKINOUT", "P3"),
    "MSG-028": ("PAYMENTS_T2", "P3"),   # pending, $340
    "MSG-029": ("TS_URGENT", "P1"),     # host's brother won't leave
    "MSG-030": ("CS_WIFI", "P3"),
    "MSG-031": ("CS_CHECKINOUT", "P2"),
    "MSG-032": ("PAYMENTS_T1", "P3"),   # partial refund decision + late check-out
    "MSG-033": ("CS_ACCESS", "P1"),     # locked out, 85-year-old, cold
    "MSG-034": ("CS_WIFI", "P3"),
    "MSG-035": ("CS_CHECKINOUT", "P3"),
    "MSG-036": ("PAYMENTS_T3", "P2"),   # $232 short of $412 -> discrepancy
    "MSG-037": ("CS_ACCESS", "P1"),
    "MSG-038": ("CS_CHECKINOUT", "P3"),
    "MSG-039": ("CS_CHECKINOUT", "P2"),
    "MSG-040": ("PAYMENTS_T1", "P3"),
    "MSG-041": ("TS_URGENT", "P1"),     # minor injury
    "MSG-042": ("CS_CHECKINOUT", "P3"),
    "MSG-043": ("CS_CHECKINOUT", "P3"),
    "MSG-044": ("TS_EMERGENCY", "P0"),  # host blocking door
    "MSG-045": ("CS_WIFI", "P3"),
    "MSG-046": ("CS_CHECKINOUT", "P2"),
    "MSG-047": ("CS_GENERAL", "P2"),    # no reply for 20 min
    "MSG-048": ("CS_ACCESS", "P1"),     # locked out, feels unsafe
    "MSG-049": ("PAYMENTS_T1", "P3"),   # approved 6 days ago
    "MSG-050": ("CS_CHECKINOUT", "P2"),
}


class TestSampleRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.msgs = {m["message_id"]: m for m in load_messages(DATA)}

    def test_all_50_labelled(self):
        self.assertEqual(set(self.msgs), set(EXPECTED))

    def test_each_message(self):
        for mid, (queue, prio) in EXPECTED.items():
            with self.subTest(mid):
                d = route(self.msgs[mid])
                self.assertEqual((d.queue, d.priority), (queue, prio), d.reason)

    def test_policy_rules(self):
        for mid in EXPECTED:
            d = route(self.msgs[mid])
            if d.primary_intent in {"lockout", "check_in", "check_out", "wifi"}:
                self.assertEqual(d.destination, "cs_agent", mid)
            if d.primary_intent in {"refund_or_charge", "host_blocking_door"}:
                self.assertEqual(d.destination, "human", mid)
        self.assertEqual(route(self.msgs["MSG-044"]).primary_intent, "host_blocking_door")

    def test_lockouts_have_escalation_timer(self):
        for mid in ("MSG-004", "MSG-033", "MSG-037", "MSG-048"):
            self.assertEqual(route(self.msgs[mid]).auto_escalate_after_min, 10, mid)


class TestRefundTiering(unittest.TestCase):
    def tier(self, status, amount):
        return refund_tier(ChargeInfo(status, amount, None, "test"))

    def test_amount_thresholds(self):
        self.assertEqual(self.tier("pending", 199.99), 1)
        self.assertEqual(self.tier("pending", 200), 2)
        self.assertEqual(self.tier("pending", 499), 2)
        self.assertEqual(self.tier("pending", 500), 3)
        self.assertEqual(self.tier("pending", None), 1)

    def test_discrepancy_bumps_tier(self):
        self.assertEqual(self.tier("duplicate_charge", 50), 2)
        self.assertEqual(self.tier("amount_mismatch", 900), 3)

    def test_charge_lookup_overrides_message(self):
        msg = {"message_id": "X", "booking_id": "B1", "received_at": "2026-11-01T00:00:00Z",
               "subject": "Refund", "message_body": "when is my refund coming?",
               "listing_country": "France", "guest_local_time": "12:00"}
        d = route(msg, {"B1": ChargeInfo("pending", 1200, 12, "charge_lookup")})
        self.assertEqual((d.queue, d.priority), ("PAYMENTS_T3", "P2"))


if __name__ == "__main__":
    unittest.main()
