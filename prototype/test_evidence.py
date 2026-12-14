"""Tests for the vague-quantity, generic-supplier and computed-total rules in evidence.py. No Groq calls."""
import copy
import json
import unittest

import r2_gold_check
from evidence import check_evidence
from extract import ROOT

QUOTE = "two of us supervisors, three own workers, six from Sub-E Power, and a couple of guys from Sub-F Cooling"
NEW_REASONS = {"vague quantity", "generic supplier", "computed from cleared count"}


def people(sub_f=2, total=13, computed=True, answer=None):
    block = {"own_supervisors": 2, "own_workers": 3, "total": total, "total_is_computed": computed,
             "subcontractors": [{"company_or_trade": "Sub-E Power", "workers": 6},
                                {"company_or_trade": "Sub-F Cooling", "workers": sub_f}],
             "source_quote": QUOTE}
    if answer:
        block["followup_quote"] = answer
    return {"personnel": block}


def new_clears(diary: dict) -> list:
    return [c for c in check_evidence(diary)[1] if c[2] in NEW_REASONS]


class VagueQuantityTest(unittest.TestCase):
    def test_couple_of_guys_is_not_two(self):
        diary, cleared = check_evidence(people())
        self.assertIn(("personnel.subcontractors[Sub-F Cooling].workers", 2, "vague quantity"), cleared)
        self.assertIsNone(diary["personnel"]["subcontractors"][1]["workers"])

    def test_stated_count_in_the_same_quote_is_kept(self):
        diary, _ = check_evidence(people())
        self.assertEqual(diary["personnel"]["subcontractors"][0]["workers"], 6)  # "six from Sub-E Power"

    def test_answered_count_is_kept(self):
        self.assertEqual(new_clears(people(answer="Two.")), [])

    def test_vague_stated_total(self):
        # "ten" is said, but in a task quote: the number rule (any quote) keeps it, this rule doesn't
        diary = {"personnel": {"total": 10, "total_is_computed": False, "subcontractors": [],
                               "source_quote": "a few guys from each crew"},
                 "work_performed": [{"what": "kerbs", "who": "", "equipment_materials": "",
                                     "duration_hours": None, "source_quote": "ten metres of kerbs"}]}
        self.assertEqual(new_clears(diary), [("personnel.total", 10, "vague quantity")])

    def test_vague_word_elsewhere_does_not_clear(self):
        diary = people()
        diary["personnel"]["source_quote"] = QUOTE.replace("a couple of guys", "two guys")
        self.assertEqual(new_clears(diary), [])


class ComputedTotalTest(unittest.TestCase):
    def test_total_built_on_cleared_count_is_cleared(self):
        diary, cleared = check_evidence(people())
        self.assertIn(("personnel.total", 13, "computed from cleared count"), cleared)
        self.assertIsNone(diary["personnel"]["total"])

    def test_stated_total_is_not_touched_by_this_rule(self):
        # a stated total is checked on its own quote ("thirteen" is said), not by this rule
        diary = people(computed=False)
        diary["personnel"]["source_quote"] += ", thirteen in total"
        cleared = check_evidence(diary)[1]
        self.assertNotIn("computed from cleared count", [c[2] for c in cleared])
        self.assertEqual(check_evidence(diary)[0]["personnel"]["total"], 13)

    def test_total_kept_when_no_count_is_cleared(self):
        diary, cleared = check_evidence(people(answer="Two."))
        self.assertEqual(diary["personnel"]["total"], 13)
        self.assertNotIn("personnel.total", [c[0] for c in cleared])


class GenericSupplierTest(unittest.TestCase):
    def test_generic_supplier_cleared(self):
        for value in ("the supplier", "supplier", "Supplier"):
            diary = {"deliveries": [{"material": "cable drums", "supplier": value, "source_quote": "x"}]}
            self.assertEqual(new_clears(diary), [("deliveries[0].supplier", value, "generic supplier")])

    def test_named_supplier_kept(self):
        diary = {"deliveries": [{"material": "rebar", "supplier": "Ruukki supplier", "source_quote": "x"}]}
        self.assertEqual(new_clears(diary), [])


class GoldCheckTest(unittest.TestCase):
    """The new rules (computed total included) clear nothing in the 10 gold diaries,
    with or without the answers."""

    def test_gold_untouched(self):
        scenarios = json.loads((ROOT / "data" / "dev_v0.json").read_text())["scenarios"]
        for s in scenarios:
            before = copy.deepcopy(s["gold_diary"])
            for path in s["missing_required"]:
                r2_gold_check.empty_field(before, path)
            for label, gold in (("full", copy.deepcopy(s["gold_diary"])), ("before answers", before)):
                with self.subTest(scenario=s["id"], gold=label):
                    self.assertEqual(new_clears(gold), [])


if __name__ == "__main__":
    unittest.main()
