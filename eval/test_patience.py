"""Patient retry on Groq's tokens-per-day 429, with a fake error, clock and sleep. No Groq."""
import contextlib
import io
import unittest

from patience import GaveUp, Patience, call_patiently, suggested_wait

TPD = ("Error code: 429 - Rate limit reached for model `m` on tokens per day (TPD): "
       "Limit 200000, Used 198097, Requested 5274. Please try again in {wait}. Need more tokens?")


class Fake429(Exception):
    status_code = 429


class FakeClock:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def flaky(fails: int, wait: str = "18m50.976s"):
    """A call that raises the fake 429 `fails` times, then returns 'reply'."""
    calls = []

    def fn():
        calls.append(1)
        if len(calls) <= fails:
            raise Fake429(TPD.format(wait=wait))
        return "reply"
    return fn, calls


def quietly(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return fn(*args), out.getvalue()


class SuggestedWaitTest(unittest.TestCase):
    def test_reads_groq_wait(self):
        self.assertAlmostEqual(suggested_wait(Fake429(TPD.format(wait="18m50.976s"))), 1130.976)
        self.assertAlmostEqual(suggested_wait(Fake429(TPD.format(wait="3m5.76s"))), 185.76)
        self.assertEqual(suggested_wait(Fake429(TPD.format(wait="1h2m3s"))), 3723)
        self.assertEqual(suggested_wait(Fake429(TPD.format(wait="450ms"))), 60)  # no usable hint

    def test_other_errors_are_not_waited_for(self):
        self.assertIsNone(suggested_wait(Fake429("Rate limit reached on tokens per minute (TPM)")))
        self.assertIsNone(suggested_wait(ValueError(TPD.format(wait="1m"))))  # not a 429


class CallPatientlyTest(unittest.TestCase):
    def test_waits_then_retries_same_call(self):
        clock, logged = FakeClock(), []
        fn, calls = flaky(fails=2)
        reply, out = quietly(call_patiently, fn, "run3/dev-002",
                             Patience(clock=clock, sleep=clock.sleep), logged.append)
        self.assertEqual(reply, "reply")
        self.assertEqual(len(calls), 3)
        self.assertEqual([round(s, 3) for s in clock.slept], [1160.976, 1160.976])  # wait + 30 s
        self.assertEqual(len(logged), 2)
        self.assertEqual(out.count("WAIT run3/dev-002"), 2)

    def test_gives_up_after_six_hours(self):
        clock = FakeClock()
        fn, calls = flaky(fails=100, wait="1h")
        with self.assertRaises(GaveUp):
            quietly(call_patiently, fn, "run3/dev-002", Patience(clock=clock, sleep=clock.sleep))
        self.assertEqual(len(clock.slept), 5)  # 5 x 1h30s fits in 6 h, a 6th does not
        self.assertLessEqual(clock.now, 6 * 3600)

    def test_other_error_is_raised_at_once(self):
        clock = FakeClock()

        def fn():
            raise ValueError("bad request")
        with self.assertRaises(ValueError):
            call_patiently(fn, "x", Patience(clock=clock, sleep=clock.sleep))
        self.assertEqual(clock.slept, [])


if __name__ == "__main__":
    unittest.main()
