from cachekit import TTLCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make(maxsize: int = 2, ttl: float = 60) -> tuple[TTLCache, Clock]:
    clock = Clock()
    return TTLCache(maxsize=maxsize, ttl=ttl, clock=clock), clock


def test_least_recently_used_is_evicted() -> None:
    cache, _ = make()
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1
    cache.set("c", 3)
    assert "a" in cache
    assert "b" not in cache
    assert cache.get("c") == 3


def test_setting_existing_key_counts_as_use_and_does_not_evict() -> None:
    cache, _ = make()
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("a", 10)
    assert len(cache) == 2
    cache.set("c", 3)
    assert cache.get("a") == 10
    assert "b" not in cache


def test_expires_at_exactly_ttl() -> None:
    cache, clock = make(ttl=10)
    cache.set("a", 1)
    clock.now = 9.999
    assert cache.get("a") == 1
    clock.now = 10.0
    assert cache.get("a") is None
    assert "a" not in cache
    assert len(cache) == 0


def test_expired_entries_do_not_evict_live_ones() -> None:
    cache, clock = make(maxsize=2, ttl=10)
    cache.set("old", 1)
    clock.now = 5
    cache.set("live", 2)
    clock.now = 11  # "old" has expired, "live" has not
    cache.set("new", 3)
    assert cache.get("live") == 2
    assert cache.get("new") == 3
    assert len(cache) == 2


def test_reset_restarts_expiry() -> None:
    cache, clock = make(ttl=10)
    cache.set("a", 1)
    clock.now = 8
    cache.set("a", 2)
    clock.now = 15
    assert cache.get("a") == 2
