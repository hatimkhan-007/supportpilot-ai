import pytest

from app.core.exceptions import RateLimitedError
from app.core.rate_limit import RateLimiter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_allows_up_to_the_limit_then_blocks():
    limiter = RateLimiter(clock=FakeClock())
    for _ in range(3):
        limiter.check("k", 3)
    with pytest.raises(RateLimitedError):
        limiter.check("k", 3)


def test_window_slides_and_retry_after_is_reported():
    clock = FakeClock()
    limiter = RateLimiter(clock=clock)
    limiter.check("k", 1)
    clock.now += 20
    with pytest.raises(RateLimitedError) as info:
        limiter.check("k", 1)
    assert info.value.headers == {"Retry-After": "40"}
    clock.now += 40.1
    limiter.check("k", 1)  # the old hit has left the window


def test_keys_are_independent():
    limiter = RateLimiter(clock=FakeClock())
    limiter.check("a", 1)
    limiter.check("b", 1)
    with pytest.raises(RateLimitedError):
        limiter.check("a", 1)


def test_blocked_attempts_do_not_extend_the_block():
    clock = FakeClock()
    limiter = RateLimiter(clock=clock)
    limiter.check("k", 1)
    for _ in range(5):
        clock.now += 5
        with pytest.raises(RateLimitedError):
            limiter.check("k", 1)
    clock.now += 60 - 25 + 0.1
    limiter.check("k", 1)


def test_reset_clears_state():
    limiter = RateLimiter(clock=FakeClock())
    limiter.check("k", 1)
    limiter.reset()
    limiter.check("k", 1)
