from throttle import TokenBucket


def test_first_request_allowed() -> None:
    assert TokenBucket(rate=1, capacity=3).allow()
