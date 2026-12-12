"""Unit tests for render.py. No Groq calls."""
import unittest

from render import diary_to_markdown

TRANSCRIPT = "Friday, eleventh of December. Light snow, minus eight. Sub-A Precast had four guys."


class RenderTest(unittest.TestCase):
    def test_quote_in_transcript_is_shown(self):
        diary = {"weather": {"conditions": "light snow", "temperature_c": -8,
                             "source_quote": "Light snow, minus eight."}}
        md = diary_to_markdown(diary, TRANSCRIPT)
        self.assertIn("**weather**: conditions: light snow, temperature_c: -8", md)
        self.assertIn('"Light snow, minus eight."', md)
        self.assertNotIn("unconfirmed", md)

    def test_missing_or_wrong_quote_is_unconfirmed(self):
        diary = {"site": {"value": "Koivurinne", "source_quote": ""},
                 "author": {"value": "Mikko", "source_quote": "This is Mikko"}}
        lines = diary_to_markdown(diary, TRANSCRIPT).splitlines()
        self.assertEqual(lines, ["- **site**: Koivurinne — **unconfirmed**",
                                 "- **author**: Mikko — **unconfirmed**"])

    def test_followup_answer_confirms(self):
        diary = {"safety": {"incidents": "none", "source_quote": "", "followup_quote": "none"}}
        self.assertIn('answer: "none"', diary_to_markdown(diary, TRANSCRIPT))

    def test_list_items_and_subcontractors(self):
        diary = {"personnel": {"subcontractors": [{"company_or_trade": "Sub-A Precast", "workers": 4}],
                               "total_is_computed": False,
                               "source_quote": "Sub-A Precast had four guys."},
                 "work_performed": [{"what": "slabs", "source_quote": ""}]}
        md = diary_to_markdown(diary, TRANSCRIPT)
        self.assertIn("subcontractors: Sub-A Precast 4", md)
        self.assertIn("- **work_performed[0]**: what: slabs — **unconfirmed**", md)

    def test_empty_diary(self):
        self.assertEqual(diary_to_markdown({}, TRANSCRIPT), "_Empty diary._")


if __name__ == "__main__":
    unittest.main()
