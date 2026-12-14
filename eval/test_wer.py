"""Unit tests for eval/wer.py on toy examples. No Groq calls, no files read."""
import unittest

from wer import normalize, overall, wer_counts


class WerTest(unittest.TestCase):
    def test_toy_example(self):
        r = wer_counts("the cat sat", "the cat sit down")  # 1 substitution + 1 insertion
        self.assertEqual((r["sub"], r["del"], r["ins"], r["ref_words"]), (1, 0, 1, 3))
        self.assertAlmostEqual(r["wer"], 2 / 3)

    def test_deletion_and_perfect(self):
        self.assertEqual(wer_counts("a b c", "a c")["del"], 1)
        self.assertEqual(wer_counts("a b c", "a b c")["wer"], 0.0)

    def test_empty_hypothesis_is_all_deletions(self):
        self.assertEqual(wer_counts("one two", "")["wer"], 1.0)

    def test_overall_sums_errors_not_mean(self):
        a = wer_counts("a b c d", "a b c d")         # 0 / 4
        b = wer_counts("x y", "z y")                 # 1 / 2
        self.assertAlmostEqual(overall([a, b])["wer"], 1 / 6)


class NormalizeTest(unittest.TestCase):
    def same(self, a, b):
        self.assertEqual(normalize(a), normalize(b), f"{a!r} vs {b!r}")

    def test_case_and_punctuation(self):
        self.same("Block A, Mikko again.", "block a mikko again")
        self.assertEqual(normalize("don't"), ["don't"])

    def test_numbers(self):
        self.same("Minus 8,", "minus eight")
        self.same("twenty-two", "22")
        self.assertEqual(normalize("eleven guys"), ["11", "guys"])

    def test_ordinals(self):
        self.same("the 10th of December", "the tenth of December")
        self.same("twenty-first", "21st")

    def test_times(self):
        self.same("7:30", "seven thirty")
        self.same("7.30", "7 30")
        self.same("seven o'clock", "7")
        self.same("7:00", "7")

    def test_units_metres(self):
        self.same("3 meters", "3 metres")
        self.same("1 meter", "1 metres")
        self.same("3 m", "three metres")
        self.same("3m", "3 metres")

    def test_units_cubic_metres(self):
        self.same("12 m3", "twelve cubic metres")
        self.same("12m³", "12 cubic meters")

    def test_fillers_and_ok(self):
        self.same("Uh, um, OK so", "okay so")


if __name__ == "__main__":
    unittest.main()
