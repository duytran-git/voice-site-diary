"""Unit tests for the eval matchers, path mapping and simulated answers. No Groq calls."""
import unittest

from match import date_ok, is_correct, kind_of, recall, tokens
from metrics import (NOT_ASK, TOP_FIELDS, answered_paths, fabrication_group, find_guesses,
                     guess_counts, is_forbidden, not_ask_paths, question_stats, score_fabrication,
                     score_values, unscored_phrases)
from report import unscored_note
from simanswers import simulate
from walk import leaves, to_gold_path


def task(what, who="", hours=None, quote=""):
    return {"what": what, "who": who, "equipment_materials": "", "duration_hours": hours,
            "source_quote": quote}


class MatchTest(unittest.TestCase):
    def test_number_words_become_digits(self):
        self.assertEqual(tokens("twenty one guys, eleven m3"), ["21", "guys", "11", "m", "3"])

    def test_ordinals_become_digits(self):
        self.assertEqual(tokens("first second tenth"), ["1", "2", "10"])
        self.assertEqual(tokens("1st 2nd 3rd 4th 10th"), ["1", "2", "3", "4", "10"])
        self.assertEqual(tokens("third floor"), tokens("Floor 3")[::-1])

    def test_ordinal_location_matches_but_partial_still_wrong(self):
        self.assertTrue(is_correct("work_performed[0].location", "Floor 4", "fourth floor"))
        # spot-check row 15 (Duy agreed 'wrong'): grid 1-6 missing, recall 2/5 < 0.5
        self.assertFalse(is_correct("work_performed[0].location", "Floor 4, grid 1-6", "fourth floor"))

    def test_numbers_exact_no_tolerance(self):
        self.assertTrue(is_correct("work_performed[0].duration_hours", 5.5, "5.5"))
        self.assertFalse(is_correct("work_performed[0].duration_hours", 8, 7))

    def test_date_skips_metadata_parts(self):
        self.assertTrue(date_ok("14.12.2026", "14", ["month", "year"]))
        self.assertTrue(date_ok("11.12.2026", "11.12", ["year"]))
        self.assertFalse(date_ok("10.12.2026", "10.12", []))
        self.assertTrue(date_ok("10.12.2026", "2026-12-10", []))

    def test_none_class(self):
        self.assertTrue(is_correct("safety.incidents", "none", "No incidents"))
        self.assertTrue(is_correct("safety.incidents", "none", "nobody got hurt"))
        self.assertFalse(is_correct("safety.incidents", "none", "cut finger"))

    def test_free_text_stems(self):
        self.assertGreaterEqual(recall("heavy snow (morning)", "snowing quite heavily"), 0.5)
        self.assertFalse(is_correct("site.value", "Koivurinne Block A", "Harjula school"))

    def test_who_needs_gold_headcount(self):
        self.assertTrue(is_correct("work_performed[0].who", "Sub-A Precast, 4 workers",
                                   "Sub-A Precast, four men"))
        self.assertFalse(is_correct("work_performed[0].who", "Sub-A Precast, 4 workers",
                                    "Sub-A Precast"))

    def test_kinds(self):
        self.assertEqual(kind_of("date.value"), "date")
        self.assertEqual(kind_of("work_performed[2].work_phase"), "enum")
        self.assertEqual(kind_of("deliveries[0].on_time"), "enum")
        self.assertEqual(kind_of("equipment_on_site[0]"), "text")


class WalkTest(unittest.TestCase):
    def test_list_items_paired_by_words_not_position(self):
        gold = {"work_performed": [task("slab installation"), task("stair formwork")]}
        ext = {"work_performed": [task("stair formwork"), task("slab installation")]}
        pairs = {p: e for p, g, e in leaves(gold, ext) if p.endswith("what")}
        self.assertEqual(pairs["work_performed[0].what"], "slab installation")
        self.assertEqual(to_gold_path("work_performed[0].who", ext, gold), "work_performed[1].who")

    def test_extra_item_is_labelled(self):
        gold = {"work_performed": [task("slab installation")]}
        ext = {"work_performed": [task("slab installation"), task("crane repair")]}
        self.assertIn(("work_performed[+1].what", None, "crane repair"), list(leaves(gold, ext)))

    def test_subcontractor_name_maps_to_gold(self):
        gold = {"personnel": {"subcontractors": [{"company_or_trade": "Sub-G Roofing", "workers": 4}]}}
        ext = {"personnel": {"subcontractors": [{"company_or_trade": "Sub-G Roofing roofers",
                                                 "workers": None}]}}
        self.assertEqual(to_gold_path("personnel.subcontractors[Sub-G Roofing roofers].workers",
                                      ext, gold), "personnel.subcontractors[Sub-G Roofing].workers")


SCENARIO = {
    "transcript": "The roofers laid membrane. Safety was fine.",
    "gold_diary": {"weather": {"temperature_c": -4, "followup_quote": "Minus four."},
                   "work_performed": [task("membrane laying", hours=8)]},
    "missing_required": ["weather.temperature_c", "work_performed[0].duration_hours"],
    "expected_followups": [
        {"targets": ["weather.temperature_c"], "simulated_answer": "Minus four."},
        {"targets": ["work_performed[0].duration_hours"], "simulated_answer": "Eight hours."}],
    "must_not_ask": ["safety (stated)"],
}


class AnswerAndQuestionTest(unittest.TestCase):
    def diary(self):
        return {"weather": {"temperature_c": None, "source_quote": ""},
                "work_performed": [task("membrane laying", quote="The roofers laid membrane.")]}

    def test_gold_value_with_verbatim_answer(self):
        questions = [{"targets": ["weather.temperature_c"]},
                     {"targets": ["work_performed[0].duration_hours", "work_performed[0].who"]}]
        got = simulate(SCENARIO, self.diary(), questions)
        self.assertEqual(got, [("weather.temperature_c", -4, "Minus four."),
                               ("work_performed[0].duration_hours", 8, "Eight hours.")])

    def test_question_stats(self):
        questions = [{"targets": ["safety"]}, {"targets": ["weather.temperature_c"]}]
        missing = ["safety", "weather.temperature_c", "work_performed[0].duration_hours"]
        stats = question_stats(SCENARIO, self.diary(), questions, missing)
        self.assertEqual((stats["questions"], stats["needed"], stats["must_not"],
                          stats["cap_dropped"]), (2, 1, 1, 1))

    def test_unknown_must_not_ask_phrase_names_the_phrase(self):
        with self.assertRaisesRegex(ValueError, "'colour of the crane' has no entry in NOT_ASK"):
            not_ask_paths("colour of the crane (not said)")
        scenario = SCENARIO | {"must_not_ask": ["colour of the crane"]}
        with self.assertRaisesRegex(ValueError, "colour of the crane"):
            question_stats(scenario, self.diary(), [], [])

    def test_holdout_phrase_mappings(self):
        self.assertEqual(not_ask_paths("wind speed (stated)"), ["weather.wind_ms"])
        self.assertEqual(NOT_ASK["anything"], list(TOP_FIELDS))
        self.assertNotIn("safety", NOT_ASK["anything except safety"])
        self.assertEqual(len(NOT_ASK["anything except safety"]), len(TOP_FIELDS) - 1)
        self.assertEqual(NOT_ASK["name of the facility team person"],
                         ["instructions_received.from", "inspections.inspector", "work_performed.who"])
        self.assertTrue(is_forbidden("weather", NOT_ASK["anything"]))
        self.assertFalse(is_forbidden("safety.incidents", NOT_ASK["anything except safety"]))

    def test_unscored_constraint_footnote(self):
        scenario = SCENARIO | {"must_not_ask": ["more than one question", "weather (stated)"]}
        self.assertEqual(not_ask_paths("more than one question"), [])
        self.assertEqual(unscored_phrases([scenario]), ["more than one question"])
        self.assertEqual(unscored_note(["more than one question"])[0],
                         "1 must_not_ask constraint ('more than one question') not scored")
        self.assertEqual(unscored_note([]), [])

    def test_parent_target_hits_child_forbidden(self):
        self.assertTrue(is_forbidden("safety", ["safety.toolbox_talk"]))
        self.assertFalse(is_forbidden("weather.conditions", ["safety"]))

    def test_fabrication_needs_real_quote(self):
        diary = {"site": {"value": "X", "source_quote": "not said"},
                 "date": {"value": "1.1", "source_quote": "Safety was fine."},
                 "weather": {"temperature_c": -4, "source_quote": "", "followup_quote": "Minus four."}}
        counts = score_fabrication(diary, SCENARIO["transcript"], {"Minus four."})
        self.assertEqual((counts["vals_all"], counts["fab_all"], counts["fab_date"]), (3, 1, 0))

    def test_fabrication_groups(self):
        self.assertEqual(fabrication_group("personnel.subcontractors[0].workers"), "personnel")
        self.assertEqual(fabrication_group("deviations_delays[1].impact_hours"), "hours")
        self.assertIsNone(fabrication_group("work_performed[0].work_phase"))


COUPLE = {  # dev-010 pattern: "a couple of guys" is not a headcount
    "id": "toy", "transcript": "Three own workers and a couple of guys from Sub-F Cooling. "
                               "Sub-F Cooling pressure tested the pipes.",
    "missing_required": ["personnel.subcontractors[Sub-F Cooling].workers", "personnel.total",
                         "work_performed[0].who"],
    "gold_diary": {
        "personnel": {"own_workers": 3, "total": 5, "total_is_computed": True,
                      "subcontractors": [{"company_or_trade": "Sub-F Cooling", "workers": 2}],
                      "source_quote": "Three own workers and a couple of guys from Sub-F Cooling",
                      "followup_quote": "Two."},
        "work_performed": [task("pressure test", "Sub-F Cooling, 2 workers",
                                quote="Sub-F Cooling pressure tested the pipes")]},
}


def couple_diary(workers=2, who="Sub-F Cooling (2 men)"):
    return {"personnel": {"own_workers": 3, "total": 3 + (workers or 0), "total_is_computed": True,
                          "subcontractors": [{"company_or_trade": "Sub-F Cooling", "workers": workers}],
                          "source_quote": "Three own workers and a couple of guys from Sub-F Cooling"},
            "work_performed": [task("pressure test", who, quote="Sub-F Cooling pressure tested the pipes")]}


class GuessTest(unittest.TestCase):
    def test_unsaid_numbers_are_guesses(self):
        guessed = find_guesses(COUPLE, couple_diary(), set())
        self.assertEqual(guessed, {"personnel.subcontractors[0].workers", "personnel.total",
                                   "work_performed[0].who"})
        self.assertEqual(guess_counts(guessed), {"fab_all": 3, "fab_personnel": 2})

    def test_guess_is_never_correct(self):
        diary = couple_diary()
        before, _, _ = score_values(COUPLE, diary)
        after, _, _ = score_values(COUPLE, diary, find_guesses(COUPLE, diary, set()))
        self.assertEqual(before["tp"] - after["tp"], 3)
        self.assertEqual(after["req_gold"], before["req_gold"])
        self.assertEqual(before["req_ok"] - after["req_ok"], 2)  # total and who are required

    def test_answered_count_is_not_a_guess_and_frees_computed_total(self):
        diary = couple_diary()
        answers = [("personnel.subcontractors[Sub-F Cooling].workers", 2, "Two.")]
        answered = answered_paths(COUPLE, diary, answers)
        self.assertEqual(answered, {"personnel.subcontractors[0].workers"})
        self.assertEqual(find_guesses(COUPLE, diary, answered), {"work_performed[0].who"})

    def test_computed_total_on_blank_count_is_a_guess(self):
        diary = couple_diary(workers=None)
        diary["personnel"]["total"] = 5  # the model summed a count it left blank
        self.assertIn("personnel.total", find_guesses(COUPLE, diary, set()))

    def test_computed_total_on_blank_own_count_is_a_guess(self):
        diary = couple_diary()
        diary["personnel"]["own_workers"] = None  # gold has 3
        answered = {"personnel.subcontractors[0].workers"}
        self.assertIn("personnel.total", find_guesses(COUPLE, diary, answered))

    def test_unstated_own_count_does_not_make_a_guess(self):
        # own_supervisors is blank in gold and extraction: nothing missing behind the total
        diary = couple_diary()
        diary["personnel"]["own_supervisors"] = None
        answered = {"personnel.subcontractors[0].workers"}
        self.assertNotIn("personnel.total", find_guesses(COUPLE, diary, answered))

    def test_who_with_only_said_words_is_kept(self):
        # (its computed total, 3 with Sub-F blank, is a guess: see the tests above)
        guessed = find_guesses(COUPLE, couple_diary(None, "Sub-F Cooling"), set())
        self.assertNotIn("work_performed[0].who", guessed)


if __name__ == "__main__":
    unittest.main()
