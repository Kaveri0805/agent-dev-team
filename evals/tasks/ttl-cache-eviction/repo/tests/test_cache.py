from cachekit import TTLCache


def test_set_and_get() -> None:
    cache = TTLCache(maxsize=2, ttl=60)
    cache.set("a", 1)
    assert cache.get("a") == 1
    assert cache.get("missing", "x") == "x"
