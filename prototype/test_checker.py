"""Quote matching (checker.quote_in_transcript), shared by pipeline and eval. No Groq calls."""
import unittest

from checker import check_quotes, quote_in_transcript

TRANSCRIPT = "Okay.  We had twelve guys on site,\nno wait, fourteen."


class QuoteMatchTest(unittest.TestCase):
    def test_case_is_ignored(self):  # dev-003 run 2: quote started 'we had', transcript 'We had'
        self.assertTrue(quote_in_transcript("we had twelve guys", TRANSCRIPT))

    def test_whitespace_is_normalized(self):
        self.assertTrue(quote_in_transcript("on site, no wait,  fourteen", TRANSCRIPT))
        self.assertTrue(quote_in_transcript("Okay. We had", TRANSCRIPT))

    def test_words_and_punctuation_still_must_match(self):
        self.assertFalse(quote_in_transcript("we had fourteen guys", TRANSCRIPT))
        self.assertFalse(quote_in_transcript("on site no wait", TRANSCRIPT))

    def test_empty_quote_never_matches(self):
        self.assertFalse(quote_in_transcript("  ", TRANSCRIPT))

    def test_check_quotes_uses_the_same_rule(self):
        diary = {"personnel": {"total": 14, "source_quote": "WE HAD twelve guys"}}
        self.assertEqual(check_quotes(diary, TRANSCRIPT), (1, 1, []))


if __name__ == "__main__":
    unittest.main()
