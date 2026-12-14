"""Final holdout run: eval/eval.py --set test --runs 1 (CLAUDE.md "Final test run").

Only Duy starts this, once, on day 5, after the checklist in CLAUDE.md.
Usage: .venv/bin/python eval/run_final.py --dry-run   (paths, flags, must_not_ask phrase keys only)
       .venv/bin/python eval/run_final.py             (the real run: Groq, reads the holdout once)
"""
import argparse

import eval as evaluation


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="check paths and flags only")
    args = parser.parse_args(argv)
    evaluation.main(["--set", "test", "--runs", "1"] + (["--dry-run"] if args.dry_run else []))


if __name__ == "__main__":
    main()
