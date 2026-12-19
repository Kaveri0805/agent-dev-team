import pytest
from throttle import TokenBucket


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def make(rate: float = 2, capacity: int = 3) -> tuple[TokenBucket, Clock]:
    clock = Clock()
    return TokenBucket(rate=rate, capacity=capacity, clock=clock), clock


def burst(bucket: TokenBucket) -> int:
    return sum(bucket.allow() for _ in range(50))


def test_fresh_bucket_allows_exactly_capacity() -> None:
    bucket, _ = make(capacity=3)
    assert burst(bucket) == 3


def test_idle_time_never_exceeds_capacity() -> None:
    bucket, clock = make(capacity=3)
    burst(bucket)
    clock.now += 10_000
    assert burst(bucket) == 3


def test_refills_from_last_update() -> None:
    bucket, clock = make(rate=2, capacity=3)
    burst(bucket)
    clock.now += 0.25
    assert not bucket.allow()  # half a token
    clock.now += 0.25
    assert bucket.allow()  # now a whole token
    assert not bucket.allow()
    clock.now += 0.5
    assert bucket.allow()


def test_retry_after() -> None:
    bucket, clock = make(rate=2, capacity=1)
    assert bucket.retry_after() == 0.0
    assert bucket.allow()
    assert bucket.retry_after() == pytest.approx(0.5)
    clock.now += 0.25
    assert bucket.retry_after() == pytest.approx(0.25)
    clock.now += 0.25
    assert bucket.retry_after() == 0.0
