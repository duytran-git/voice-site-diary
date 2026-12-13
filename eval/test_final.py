"""--set test / --dry-run never read data/holdout/ beyond must_not_ask phrase keys. No Groq.

Every way to open a file is patched to fail on any path containing 'holdout', so a test
fails if the holdout would be read, and nothing is read if it would. must_not_ask_keys, the
one reader the dry run may use, is replaced by a stub."""
import builtins
import io
import pathlib
import unittest
from contextlib import ExitStack, redirect_stdout
from unittest import mock

import eval as evaluation
import run_final


class HoldoutRead(AssertionError):
    pass


def guard(real):
    def wrapper(*args, **kwargs):
        if any("holdout" in str(a) for a in args[:1]):
            raise HoldoutRead(f"tried to open {args[0]}")
        return real(*args, **kwargs)
    return wrapper


class NoHoldoutRead(ExitStack):
    def __init__(self, keys=("safety", "weather")):
        super().__init__()
        self.keys = set(keys)

    def __enter__(self):
        super().__enter__()
        self.enter_context(mock.patch.object(builtins, "open", guard(builtins.open)))
        self.enter_context(mock.patch.object(io, "open", guard(io.open)))
        for name in ("open", "read_text", "read_bytes"):
            self.enter_context(mock.patch.object(pathlib.Path, name, guard(getattr(pathlib.Path, name))))
        self.enter_context(mock.patch.object(evaluation, "load_scenarios",
                                             side_effect=HoldoutRead("load_scenarios called")))
        self.enter_context(mock.patch.object(evaluation, "must_not_ask_keys", return_value=self.keys))
        return self


def run(fn, argv, keys=("safety", "weather")):
    """Call fn(argv); return (exit code or message, printed text)."""
    out = io.StringIO()
    with NoHoldoutRead(keys), redirect_stdout(out), mock.patch.object(evaluation, "Patience",
                                                                 side_effect=HoldoutRead("Groq")):
        try:
            fn(argv)
        except SystemExit as stop:
            return stop.code, out.getvalue()
    return None, out.getvalue()


class SetTest(unittest.TestCase):
    def test_paths_per_set(self):
        self.assertEqual(evaluation.SETS["dev"]["data"].name, "dev_v0.json")
        self.assertEqual(evaluation.SETS["test"]["data"].parts[-2:], ("holdout", "test_v0.json"))
        self.assertNotEqual(evaluation.SETS["test"]["scoreboard"], evaluation.SETS["dev"]["scoreboard"])
        self.assertNotEqual(evaluation.SETS["test"]["runs_dir"], evaluation.SETS["dev"]["runs_dir"])

    def test_dry_run_test_set_does_not_read_holdout(self):
        code, text = run(evaluation.main, ["--dry-run", "--set", "test", "--runs", "1"])
        self.assertIn("data file exists: data/holdout/test_v0.json", text)
        self.assertIn(code, (0, 1))  # 1 only when a path check fails on this machine

    def test_run_final_dry_run_does_not_read_holdout(self):
        code, text = run(run_final.main, ["--dry-run"])
        self.assertIn("dry run:", text)

    def test_dry_run_checks_must_not_ask_phrases(self):
        code, text = run(evaluation.main, ["--dry-run", "--set", "test", "--runs", "1"])
        self.assertIn("PASS  every must_not_ask phrase maps in NOT_ASK", text)
        code, text = run(evaluation.main, ["--dry-run", "--set", "test", "--runs", "1"],
                         keys=("safety", "colour of the crane"))
        self.assertEqual(code, 1)
        self.assertIn("FAIL  every must_not_ask phrase maps in NOT_ASK (unmapped: 'colour of the crane')",
                      text)

    def test_dev_phrases_all_map(self):
        keys = evaluation.must_not_ask_keys(evaluation.SETS["dev"]["data"])
        self.assertEqual(evaluation.unmapped_phrases(keys), [])

    def test_real_test_run_refused_without_one_run(self):
        code, _ = run(evaluation.main, ["--set", "test", "--runs", "3"])
        self.assertIn("--runs must be 1", code)

    def test_real_test_run_refused_without_final_tag(self):
        with mock.patch.object(evaluation, "final_tags", return_value=[]):
            code, _ = run(evaluation.main, ["--set", "test", "--runs", "1"])
        self.assertIn("final-* tag", code)


if __name__ == "__main__":
    unittest.main()
