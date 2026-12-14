"""The bottleneck every API call goes through, for GitHub and for Hugging Face.

Calls are made one at a time, never in parallel. A mode sets:
  gap       the least time between two calls, in seconds
  reserve   the share of the host's rate limit left unspent, for whatever else uses the same limit
  retries   how often a throttled or failed call is tried again
  max_wait  the longest single wait, in seconds; when the host asks for more, the run stops instead

No mode ignores the host: when it says wait (Retry-After, or a spent limit with a reset time), every mode waits.
"""
import collections, time

Mode = collections.namedtuple("Mode", "gap reserve retries max_wait")

MODES = {
    "casual": Mode(gap=2.0, reserve=0.5, retries=2, max_wait=900),
    "intense": Mode(gap=0.5, reserve=0.2, retries=4, max_wait=3600),
    "dangerous": Mode(gap=0.0, reserve=0.0, retries=5, max_wait=3600),
}
DEFAULT_MODE = "casual"
WARNING = ("dangerous mode: no gap between calls and no reserve. It can spend the whole rate limit, which your other "
           "tools share, and a host may restrict an account or address that calls this fast.")


class Throttled(RuntimeError):
    """The host asked for a longer wait than the mode allows, or kept refusing."""


# One answer from a host. remaining/limit/reset_in/retry_after are None when the host did not say.
Reply = collections.namedtuple("Reply", "value status throttled remaining limit reset_in retry_after",
                               defaults=(False, None, None, None, None))


class Bottleneck:
    def __init__(self, mode=DEFAULT_MODE, gap=None, log=print, clock=time.monotonic, sleep=time.sleep):
        if mode not in MODES:
            raise ValueError(f"unknown mode: {mode}; known: {', '.join(MODES)}")
        if gap is not None and not 0 <= gap < float("inf"):
            raise ValueError("pace must be zero or more seconds")
        self.mode, m = mode, MODES[mode]
        self.rules = m if gap is None else m._replace(gap=gap)
        self.log, self._clock, self._sleep = log, clock, sleep
        self.calls, self._last, self._budgets = 0, None, {}
        if mode == "dangerous":
            log(WARNING)

    def _wait(self, seconds, why):
        if seconds > self.rules.max_wait:
            raise Throttled(f"{why}: the wait is {seconds:.0f} s, more than {self.mode} mode allows "
                            f"({self.rules.max_wait} s). Try again later.")
        if seconds > 0:
            self.log(f"{why}: waiting {seconds:.0f} s")
            self._sleep(seconds)

    def _before(self, bucket):
        remaining, limit, reset_at = self._budgets.get(bucket, (None, None, None))
        if remaining is not None and limit and reset_at is not None:
            left = reset_at - self._clock()
            if left > 0 and remaining <= limit * self.rules.reserve:
                self._wait(left + 1, f"{bucket} limit: {remaining} of {limit} calls left, {self.mode} mode keeps "
                                     f"{self.rules.reserve:.0%}")
                del self._budgets[bucket]
        if self._last is not None:
            gap = self.rules.gap - (self._clock() - self._last)
            if gap > 0:
                self._sleep(gap)

    def call(self, bucket, request):
        """Run request() -> Reply when its turn comes. bucket names the rate limit it counts against."""
        for attempt in range(self.rules.retries + 1):
            self._before(bucket)
            self.calls += 1
            try:
                r = request()
            finally:
                self._last = self._clock()
            if r.remaining is not None and r.limit and r.reset_in is not None:
                self._budgets[bucket] = (r.remaining, r.limit, self._last + r.reset_in)
            if not r.throttled and r.status < 500:
                return r
            if attempt == self.rules.retries:
                break
            if r.retry_after is not None:
                wait = r.retry_after
            elif r.throttled and r.remaining == 0 and r.reset_in is not None:
                wait = r.reset_in + 1
            else:  # GitHub asks for at least a minute after a secondary limit; a server error needs less
                wait = (60 if r.throttled else 5) * 2 ** attempt
            self._budgets.pop(bucket, None)
            self._wait(wait, f"{bucket}: " + ("the host is throttling" if r.throttled else f"error {r.status}"))
        if r.throttled:
            raise Throttled(f"{bucket}: still throttled after {self.rules.retries + 1} tries. Try again later.")
        return r
