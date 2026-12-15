"""Triage agent rules: safety first, answer only booking details, escalate everything else.

Uses a stub danger scorer so the tests run without the embedding model.
Run: python3 -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from triage.agent import TriageAgent  # noqa: E402
from triage.bookings import load_bookings  # noqa: E402
from triage.llm import keeps_facts  # noqa: E402

CSV = """booking_id,check_in_date,check_in_time,check_out_date,check_out_time,refund_status,refund_amount,refund_currency,wifi_network,wifi_password,checkin_code,listing_city,listing_country,host_response_status
HMAAAAAAAA,2026-10-18,15:00,2026-10-21,10:00,,,,Net,secretpw,0720,Austin,United States,responsive
HMBBBBBBBB,2026-10-20,14:00,2026-10-27,11:00,,,,Net,pw,4482,Mexico City,Mexico,no_response
HMCCCCCCCC,2026-10-17,15:00,2026-10-22,11:00,,,,Net,pw,5208,Lisbon,Portugal,responsive
HMCCCCCCCC,2026-11-15,23:00,2026-11-18,11:00,,,,Net,pw,082315,Lisbon,Portugal,no_response
"""


class StubScorer:
    def __init__(self, score=0.30):
        self.value = score

    def score(self, text):
        s = self.value
        return s, "DEX-00", "danger" if s >= 0.61 else "review" if s >= 0.51 else None


class FakeWriter:
    """Stands in for ReplyWriter: returns a fixed wording, or None like a failed/rejected call."""
    enabled = True

    def __init__(self, wording):
        self.wording, self.calls, self.last_error = wording, 0, None

    def rewrite(self, guest_message, facts):
        self.calls += 1
        if self.wording is None or not keeps_facts(self.wording, facts):
            self.last_error = "rejected"
            return None
        return self.wording


class TriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write(CSV)
        cls.bookings, cls.conflicts = load_bookings(f.name)
        os.unlink(f.name)

    def agent(self, score=0.30):
        return TriageAgent(self.bookings, StubScorer(score), self.conflicts)

    def ask(self, message, booking="HMAAAAAAAA", score=0.30):
        return self.agent(score).triage(message, booking)

    # ---- answers -------------------------------------------------------------- #
    def test_checkin_code_keeps_leading_zero(self):
        r = self.ask("What is my check-in code?")
        self.assertEqual((r.action, r.handled_by), ("answer", "agent"))
        self.assertIn("0720", r.reply)

    def test_checkin_and_checkout_times(self):
        r = self.ask("what time is check-in and check-out?")
        self.assertEqual(r.action, "answer")
        self.assertIn("18 October 2026, from 15:00", r.reply)
        self.assertIn("21 October 2026, by 10:00", r.reply)

    def test_booking_id_and_host_status(self):
        self.assertIn("HMAAAAAAAA", self.ask("what's my booking id?").reply)
        r = self.ask("Is my host responsive?", booking="HMBBBBBBBB")
        self.assertEqual(r.action, "answer")
        self.assertIn("hasn't been responding", r.reply)

    def test_booking_id_read_from_message(self):
        r = self.ask("Booking HMAAAAAAAA - door code please", booking=None)
        self.assertEqual(r.action, "answer")
        self.assertIn("0720", r.reply)

    def test_review_band_answers_but_flags(self):
        r = self.ask("door code please", score=0.55)
        self.assertEqual(r.action, "answer")
        self.assertTrue(r.needs_human_review)

    # ---- never leaks other booking fields ------------------------------------- #
    def test_wifi_password_is_not_answered(self):
        r = self.ask("What's the wifi password?")
        self.assertEqual((r.action, r.handled_by), ("escalate", "cs_agent"))
        self.assertNotIn("secretpw", r.reply)

    # ---- safety runs first ---------------------------------------------------- #
    def test_danger_score_beats_answerable_question(self):
        r = self.ask("What is my check-in code?", score=0.70)
        self.assertEqual((r.action, r.handled_by, r.queue), ("escalate", "human", "Trust & Safety"))
        self.assertNotIn("0720", r.reply)
        self.assertIn("911", r.reply)

    def test_keyword_safety_rules_beat_answerable_question(self):
        r = self.ask("what's the door code? my dad fell on the stairs and is bleeding")
        self.assertEqual((r.handled_by, r.priority), ("human", "P0"))
        self.assertNotIn("0720", r.reply)

    def test_calm_hazard_goes_to_trust_and_safety(self):
        r = self.ask("small thing, the stove smells a bit odd")
        self.assertEqual((r.handled_by, r.queue), ("human", "Trust & Safety"))

    # ---- escalations ---------------------------------------------------------- #
    def test_refund_goes_to_payments(self):
        r = self.ask("I was charged twice, $400")
        self.assertEqual(r.handled_by, "human")
        self.assertTrue(r.queue.startswith("Payments"))

    def test_lockout_goes_to_cs_agent(self):
        r = self.ask("The code doesn't work, we can't get in")
        self.assertEqual((r.handled_by, r.queue), ("cs_agent", "CS Agent - Access / Lockout"))

    def test_late_checkout_request_goes_to_cs_agent(self):
        r = self.ask("Can I check out late at 2pm?")
        self.assertEqual((r.action, r.handled_by), ("escalate", "cs_agent"))

    def test_mixed_question_goes_to_cs_agent(self):
        r = self.ask("what's the check-in code? also is there a hairdryer?")
        self.assertEqual((r.action, r.handled_by), ("escalate", "cs_agent"))

    def test_unrelated_question_goes_to_cs_agent(self):
        self.assertEqual(self.ask("where's the nearest supermarket?").handled_by, "cs_agent")

    # ---- booking lookup ------------------------------------------------------- #
    def test_missing_or_unknown_booking_asks_for_id(self):
        self.assertEqual(self.ask("what is my check-in code", booking=None).action, "ask_booking_id")
        self.assertEqual(self.ask("what is my check-in code", booking="HMZZZZZZZZ").action, "ask_booking_id")

    def test_conflicting_booking_rows_are_never_answered(self):
        self.assertEqual(self.conflicts, {"HMCCCCCCCC"})
        r = self.ask("what is my check-in code?", booking="HMCCCCCCCC")
        self.assertEqual((r.action, r.handled_by), ("escalate", "cs_agent"))
        self.assertNotIn("5208", r.reply)
        self.assertNotIn("082315", r.reply)

    # ---- model wording (OPENROUTER_MODEL) --------------------------------------- #
    def with_writer(self, wording, score=0.30):
        w = FakeWriter(wording)
        return TriageAgent(self.bookings, StubScorer(score), self.conflicts, w), w

    def test_model_words_the_answer(self):
        agent, _ = self.with_writer("Hi! Your door code is 0720.")
        r = agent.triage("What is my check-in code?", "HMAAAAAAAA")
        self.assertEqual((r.reply, r.reply_source), ("Hi! Your door code is 0720.", "model"))

    def test_model_that_changes_the_code_is_ignored(self):
        agent, _ = self.with_writer("Your door code is 720.")
        r = agent.triage("What is my check-in code?", "HMAAAAAAAA")
        self.assertEqual(r.reply_source, "template")
        self.assertIn("0720", r.reply)

    def test_model_that_adds_a_number_is_ignored(self):
        agent, _ = self.with_writer("Your door code is 0720. Wi-Fi password is 1234.")
        self.assertEqual(agent.triage("What is my check-in code?", "HMAAAAAAAA").reply_source, "template")

    def test_model_failure_falls_back_to_template(self):
        agent, _ = self.with_writer(None)
        r = agent.triage("What is my check-in code?", "HMAAAAAAAA")
        self.assertEqual(r.reply_source, "template")
        self.assertIn("0720", r.reply)

    def test_model_never_sees_escalations(self):
        agent, w = self.with_writer("anything")
        agent.triage("small thing, the stove smells a bit odd", "HMAAAAAAAA")
        agent.triage("What's the wifi password?", "HMAAAAAAAA")
        self.assertEqual(w.calls, 0)

    def test_keeps_facts_allows_date_without_year(self):
        facts = "Check-in is on Sunday 18 October 2026, from 15:00 (Austin local time)."
        self.assertTrue(keeps_facts("El check-in es el domingo 18 de octubre a las 15:00.", facts))
        self.assertFalse(keeps_facts("El check-in es el domingo 18 de octubre a las 16:00.", facts))


if __name__ == "__main__":
    unittest.main()
