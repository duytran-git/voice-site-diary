"""Tests for app.py with extract() patched: no Groq calls, no server.

Run: .venv/bin/python -m unittest test_app
"""
import contextlib
import io
import json
import unittest
from unittest import mock

import gradio as gr

import app

TRANSCRIPT = ("Friday eleventh of December 2026, Koivurinne Block A, Mikko here. Light snow today. "
              "Sub-A Precast had four guys and we had five carpenters, so nine in total. "
              "Carpenters did formwork on floor three. No incidents, no near misses, toolbox talk done.")
DIARY = {
    "date": {"value": "11.12.2026", "source_quote": "Friday eleventh of December 2026"},
    "site": {"value": "Koivurinne Block A", "source_quote": "Koivurinne Block A"},
    "author": {"value": "Mikko", "source_quote": "Mikko here"},
    "weather": {"conditions": "light snow", "temperature_c": None, "wind_ms": None,
                "source_quote": "Light snow today."},
    "personnel": {"own_supervisors": None, "own_workers": 5,
                  "subcontractors": [{"company_or_trade": "Sub-A Precast", "workers": 4}],
                  "total": 9, "total_is_computed": False,
                  "source_quote": "Sub-A Precast had four guys and we had five carpenters, so nine in total."},
    "work_performed": [{"what": "formwork", "who": "carpenters", "equipment_materials": "",
                        "duration_hours": None, "location": "floor three", "work_phase": "",
                        "phase_status": "", "source_quote": "Carpenters did formwork on floor three."}],
    "deviations_delays": [],
    "safety": {"incidents": "none", "near_misses": "none", "toolbox_talk": "done",
               "source_quote": "No incidents, no near misses, toolbox talk done."},
}


def analysed() -> dict:
    with mock.patch.object(app, "extract", return_value=json.dumps(DIARY)) as fake:
        state = app.analyse(None, TRANSCRIPT)
    fake.assert_called_once_with(TRANSCRIPT)
    return state


def grid_for(questions: list, answers: dict) -> list:
    """Fill the box grid like a user would: answers by target, other boxes blank."""
    return [[answers.get(t, "") for t in q["targets"]] + [""] * (app.BOXES - len(q["targets"]))
            for q in questions] + [[""] * app.BOXES] * (app.MAX_QUESTIONS - len(questions))


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)


class FeederTest(unittest.TestCase):
    def test_hands_out_in_order(self):
        feed = app.AnswerFeeder(["a", "b"])
        self.assertEqual([feed(), feed()], ["a", "b"])
        feed.check_all_used()

    def test_asked_too_often_raises(self):
        feed = app.AnswerFeeder(["a"])
        feed()
        with self.assertRaisesRegex(RuntimeError, "only 1 were prepared"):
            feed("  weather.temperature_c (number, blank = skip): ")

    def test_unread_answers_raise(self):
        feed = app.AnswerFeeder(["a", "b"])
        feed()
        with self.assertRaisesRegex(RuntimeError, "only 1 of 2"):
            feed.check_all_used()

    def test_mismatched_questions_raise_not_misread(self):
        state = analysed() | {"questions": []}  # page showed no boxes, but fields are missing
        with self.assertRaises(RuntimeError):
            quiet(app.finish, state, grid_for([], {}))


class FlowTest(unittest.TestCase):
    def test_analyse_asks_for_missing_fields(self):
        state = analysed()
        targets = [t for q in state["questions"] for t in q["targets"]]
        self.assertLessEqual(len(state["questions"]), app.MAX_QUESTIONS)
        self.assertIn("weather.temperature_c", targets)
        self.assertIn("work_performed[0].duration_hours", targets)

    def test_answers_merged_with_followup_quote(self):
        state = analysed()
        grid = grid_for(state["questions"], {"weather.temperature_c": "-5",
                                             "work_performed[0].duration_hours": "6.5"})
        result, warnings = quiet(app.finish, state, grid)
        self.assertEqual(warnings, [])
        self.assertEqual(result["diary"]["weather"]["temperature_c"], -5)
        self.assertEqual(result["diary"]["weather"]["followup_quote"], "-5")
        self.assertEqual(result["diary"]["work_performed"][0]["duration_hours"], 6.5)
        self.assertNotIn("weather.temperature_c", result["still_missing"])

    def test_bad_number_is_skipped_with_warning(self):
        state = analysed()
        grid = grid_for(state["questions"], {"weather.temperature_c": "cold"})
        result, warnings = quiet(app.finish, state, grid)
        self.assertEqual(warnings, ["weather.temperature_c: 'cold' is not a number, skipped"])
        self.assertIn("weather.temperature_c", result["still_missing"])

    def test_view_shows_quotes(self):
        state = analysed()
        view = app.diary_view(state["diary"], state, [])
        self.assertIn('"Koivurinne Block A"', view)
        self.assertIn("**Still missing:** none", view)


class PageTest(unittest.TestCase):
    def test_audio_and_text_together_refused(self):
        with self.assertRaises(gr.Error):
            app.get_transcript("a.mp3", "some text")

    def test_nothing_given_refused(self):
        with self.assertRaises(gr.Error):
            app.get_transcript(None, "  ")

    def test_on_make_output_count_matches_ui(self):
        with mock.patch.object(app, "extract", return_value=json.dumps(DIARY)):
            outputs = app.on_make(None, TRANSCRIPT)
        expected = 2 + app.MAX_QUESTIONS * (2 + app.BOXES) + 3
        self.assertEqual(len(outputs), expected)

    def test_ui_builds(self):
        self.assertIsInstance(app.build_ui(), gr.Blocks)


if __name__ == "__main__":
    unittest.main()
