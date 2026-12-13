"""Small in-memory rate limiting, to slow down password guessing and request spam.

It lives in the memory of one server process. That is fine for one process (the way
the project runs now). If the app is later run as several processes, the counters
must move to a shared store such as Redis.
"""
import time
from collections import defaultdict, deque
from typing import Callable

MAX_KEYS = 5000


class FailureGuard:
    """Blocks a key after too many failures inside a time window."""

    def __init__(
        self,
        max_failures: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max = max_failures
        self.window = window_seconds
        self.clock = clock
        self._fails: dict[str, deque[float]] = defaultdict(deque)

    def _trimmed(self, key: str) -> deque[float] | None:
        q = self._fails.get(key)
        if q is None:
            return None
        cutoff = self.clock() - self.window
        while q and q[0] <= cutoff:
            q.popleft()
        if not q:
            del self._fails[key]
            return None
        return q

    def wait_seconds(self, key: str) -> float:
        """0 if the key may try, otherwise how long it must wait."""
        q = self._trimmed(key)
        if q is None or len(q) < self.max:
            return 0.0
        return max(0.0, q[0] + self.window - self.clock())

    def record_failure(self, key: str) -> None:
        if len(self._fails) > MAX_KEYS:
            for k in list(self._fails):
                self._trimmed(k)
        self._fails[key].append(self.clock())

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)


class RequestLimiter:
    """Allows at most `limit` requests per key inside a time window."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> float:
        """0 if the request is allowed (and counted), otherwise seconds to wait."""
        now = self.clock()
        if len(self._hits) > MAX_KEYS:
            for k in list(self._hits):
                q = self._hits[k]
                while q and q[0] <= now - self.window:
                    q.popleft()
                if not q:
                    del self._hits[k]
        q = self._hits[key]
        while q and q[0] <= now - self.window:
            q.popleft()
        if len(q) >= self.limit:
            return max(0.0, q[0] + self.window - now)
        q.append(now)
        return 0.0


# 5 wrong passwords per account+address in 15 minutes, 20 per address.
login_by_account = FailureGuard(5, 15 * 60)
login_by_ip = FailureGuard(20, 15 * 60)
# Public POST requests (orders, payment claims, feedback, assistant, note parser).
# Guests on one restaurant Wi-Fi can share an address, so this is generous.
public_posts = RequestLimiter(60, 60)


def client_ip(request) -> str:
    return request.client.host if request.client else "unknown"