"""Patient retry for Groq's tokens-per-day limit (free tier).

On a 429 'tokens per day' error: read Groq's suggested wait ('try again in 18m50.9s'),
sleep that long + 30 s, and retry the same call. Give up once waiting would pass
6 hours in total. Any other error is raised at once (the SDK already retries short ones).
"""
import re
import time

LIMIT_SECONDS = 6 * 3600
EXTRA_SECONDS = 30
NO_HINT_SECONDS = 60  # if Groq's message has no "try again in"
TRY_AGAIN = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)s)?")


class GaveUp(Exception):
    """Waiting longer would pass the 6-hour limit."""


def suggested_wait(error: Exception) -> float | None:
    """Seconds Groq asks for on a tokens-per-day 429; None for any other error."""
    text = str(error)
    if getattr(error, "status_code", None) != 429 or "tokens per day" not in text.lower():
        return None
    m = TRY_AGAIN.search(text)
    if not m or not any(m.groups()):
        return NO_HINT_SECONDS
    hours, minutes, seconds = m.groups()
    return int(hours or 0) * 3600 + int(minutes or 0) * 60 + float(seconds or 0)


def rate_headers(error: Exception) -> dict:
    """The x-ratelimit-* and retry-after headers of a Groq error, if it has a response."""
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    return {k: v for k, v in headers.items()
            if k.lower().startswith("x-ratelimit") or k.lower() == "retry-after"}


class Patience:
    """One budget of waiting time, shared by every call of one eval command."""

    def __init__(self, limit=LIMIT_SECONDS, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self.deadline = clock() + limit

    def wait(self, seconds: float, label: str) -> bool:
        """Sleep seconds + 30 and return True, or return False if that passes the limit."""
        total = seconds + EXTRA_SECONDS
        if self.clock() + total > self.deadline:
            print(f"GIVE UP {label}: another {total / 60:.0f} min wait would pass "
                  f"{LIMIT_SECONDS // 3600} hours in total", flush=True)
            return False
        until = time.strftime("%H:%M", time.localtime(time.time() + total))
        print(f"WAIT {label}: Groq tokens-per-day limit, sleeping {total / 60:.1f} min "
              f"(retry ~{until})", flush=True)
        self.sleep(total)
        return True


def call_patiently(fn, label: str, patience: Patience, log=lambda error: None):
    """Return fn(); after each tokens-per-day 429, wait and call fn again. Raises GaveUp."""
    while True:
        try:
            return fn()
        except Exception as error:
            seconds = suggested_wait(error)
            if seconds is None:
                raise
            log(error)
            if not patience.wait(seconds, label):
                raise GaveUp(label) from error
