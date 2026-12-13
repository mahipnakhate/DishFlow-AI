from app.ratelimit import FailureGuard, RequestLimiter


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_account_is_blocked_after_too_many_failures():
    clock = Clock()
    g = FailureGuard(3, 60, clock)
    for _ in range(3):
        assert g.wait_seconds("a") == 0
        g.record_failure("a")
    assert g.wait_seconds("a") > 0


def test_block_ends_after_the_window():
    clock = Clock()
    g = FailureGuard(3, 60, clock)
    for _ in range(3):
        g.record_failure("a")
    clock.t += 61
    assert g.wait_seconds("a") == 0


def test_other_keys_are_not_affected():
    g = FailureGuard(2, 60, Clock())
    g.record_failure("a")
    g.record_failure("a")
    assert g.wait_seconds("a") > 0
    assert g.wait_seconds("b") == 0


def test_success_clears_the_failures():
    g = FailureGuard(2, 60, Clock())
    g.record_failure("a")
    g.reset("a")
    g.record_failure("a")
    assert g.wait_seconds("a") == 0


def test_request_limiter_allows_then_blocks_then_recovers():
    clock = Clock()
    lim = RequestLimiter(2, 10, clock)
    assert lim.allow("ip") == 0
    assert lim.allow("ip") == 0
    assert lim.allow("ip") > 0
    clock.t += 11
    assert lim.allow("ip") == 0


def test_request_limiter_counts_each_address_separately():
    lim = RequestLimiter(1, 10, Clock())
    assert lim.allow("a") == 0
    assert lim.allow("b") == 0
    assert lim.allow("a") > 0