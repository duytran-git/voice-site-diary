"""Tests for follow-up answers (prototype/answers.py). No Groq calls.

Run: .venv/bin/python -m unittest discover -s prototype -p "test_*.py"
"""
import unittest
from unittest import mock

import answers
import evidence
from answers import ask_and_merge, merge_answers, set_value
from evidence import check_evidence
from missing import find_missing


def make_diary() -> dict:
    """Simulated diary: task 1 has no hours, one subcontractor has no headcount."""
    return {
        "date": {"value": "10.12.2026", "source_quote": "the 10th of December, 2026"},
        "site": {"value": "Block A", "source_quote": "Block A"},
        "author": {"value": "Mikko", "source_quote": "This is Mikko"},
        "weather": {"conditions": "light snow", "temperature_c": -8, "wind_ms": None,
                    "source_quote": "minus 8 degrees, light snow"},
        "personnel": {"own_supervisors": 2, "own_workers": 5, "total": 7,
                      "total_is_computed": True,
                      "subcontractors": [{"company_or_trade": "Sub-G Roofing", "workers": None}],
                      "source_quote": "me and one other supervisor, 5 of our own carpenters"},
        "work_performed": [
            {"what": "installed slabs", "who": "our carpenters (5 men)",
             "equipment_materials": "tower crane", "duration_hours": 7,
             "source_quote": "Five men with the tower crane took them about 7 hours"},
            {"what": "formwork for the stair core", "who": "our carpenters (5 men)",
             "equipment_materials": "plywood", "duration_hours": None,
             "source_quote": "Our carpenters did formwork for the stair core. Five men. Using plywood"},
        ],
        "deviations_delays": [],
        "safety": {"incidents": "no incidents", "source_quote": "no incidents"},
    }


def typed(*lines):
    """A fake input() that returns the given lines, then raises EOFError."""
    it = iter(lines)

    def fake_input(prompt=""):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None
    return fake_input


class MergeTest(unittest.TestCase):
    def test_answers_fill_missing_fields_and_keep_followup_quote(self):
        diary = make_diary()
        merged, done = merge_answers(diary, [
            ("work_performed[1].duration_hours", 6, "6"),
            ("personnel.subcontractors[Sub-G Roofing].workers", 3, "3"),
        ])
        self.assertEqual(merged["work_performed"][1]["duration_hours"], 6)
        self.assertEqual(merged["work_performed"][1]["followup_quote"], "6")
        self.assertEqual(merged["personnel"]["subcontractors"][0]["workers"], 3)
        self.assertEqual(merged["personnel"]["followup_quote"], "3")
        self.assertEqual(len(done), 2)
        self.assertIsNone(diary["work_performed"][1]["duration_hours"])  # input not changed

    def test_total_answer_marks_total_as_stated(self):
        merged, _ = merge_answers(make_diary(), [("personnel.total", 10, "10 in total")])
        self.assertEqual(merged["personnel"]["total"], 10)
        self.assertFalse(merged["personnel"]["total_is_computed"])

    def test_set_value_refuses_missing_item(self):
        self.assertFalse(set_value(make_diary(), "work_performed[5].duration_hours", 3))

    def test_two_answers_in_one_block_make_a_list(self):
        merged, _ = merge_answers(make_diary(), [
            ("work_performed[1].duration_hours", 6, "six hours"),
            ("work_performed[1].who", "Sub-G Roofing", "Sub-G Roofing")])
        self.assertEqual(merged["work_performed"][1]["followup_quote"],
                         ["six hours", "Sub-G Roofing"])


class NoEvidenceAfterMergeTest(unittest.TestCase):
    """After merging, only find_missing() runs, never the evidence check (Duy's rule)."""

    def test_ask_and_merge_never_calls_evidence_check(self):
        boom = mock.Mock(side_effect=AssertionError("evidence check ran on merged diary"))
        with mock.patch.object(evidence, "check_evidence", boom), \
             mock.patch("builtins.print"):
            # Q1 asks Sub-G Roofing workers + personnel.total (derived), Q2 the hours
            result = ask_and_merge(make_diary(), input_fn=typed("3", "10", "6"))
        boom.assert_not_called()
        self.assertEqual(result["diary"]["work_performed"][1]["duration_hours"], 6)
        answered = {t for t, _, _ in result["answered"]}
        self.assertEqual(answered, {"personnel.subcontractors[Sub-G Roofing].workers",
                                    "personnel.total", "work_performed[1].duration_hours"})
        self.assertFalse(answered & set(result["still_missing"]))
        self.assertEqual(result["still_missing"], find_missing(result["diary"]))

    def test_answer_survives_evidence_check_if_it_ever_runs(self):
        """Safety net: evidence.quote_of() reads followup_quote, so an answer is not
        cleared even if the check runs on a merged diary by mistake."""
        merged, _ = merge_answers(make_diary(), [("work_performed[1].duration_hours", 6, "6")])
        rechecked, _ = check_evidence(merged)
        self.assertEqual(rechecked["work_performed"][1]["duration_hours"], 6)


class AskTest(unittest.TestCase):
    def test_blank_skips_and_non_number_asks_again(self):
        questions = [{"text": "Hours?", "targets": ["work_performed[1].duration_hours"]},
                     {"text": "Who?", "targets": ["work_performed[1].who"]}]
        with mock.patch("builtins.print"):
            got = answers.ask_questions(questions, input_fn=typed("six", "6.5", ""))
        self.assertEqual(got, [("work_performed[1].duration_hours", 6.5, "6.5")])

    def test_eof_counts_as_blank(self):
        questions = [{"text": "Hours?", "targets": ["work_performed[1].duration_hours"]}]
        with mock.patch("builtins.print"):
            self.assertEqual(answers.ask_questions(questions, input_fn=typed()), [])


if __name__ == "__main__":
    unittest.main()
