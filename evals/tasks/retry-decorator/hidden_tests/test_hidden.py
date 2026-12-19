import pytest
from resilience import retry


class Flaky:
    def __init__(self, failures: int, exc: type[Exception] = ConnectionError) -> None:
        self.failures = failures
        self.exc = exc
        self.calls = 0

    def __call__(self) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise self.exc(f"fail {self.calls}")
        return "ok"


def test_succeeds_after_failures_with_doubling_waits() -> None:
    waits: list[float] = []
    flaky = Flaky(failures=2)
    wrapped = retry(times=3, exceptions=(ConnectionError,), backoff=0.5, sleep=waits.append)(flaky)
    assert wrapped() == "ok"
    assert flaky.calls == 3
    assert waits == [0.5, 1.0]


def test_raises_last_error_and_no_wait_after_last_attempt() -> None:
    waits: list[float] = []
    flaky = Flaky(failures=10)
    wrapped = retry(times=3, exceptions=(ConnectionError,), backoff=1, sleep=waits.append)(flaky)
    with pytest.raises(ConnectionError, match="fail 3"):
        wrapped()
    assert flaky.calls == 3
    assert waits == [1, 2]


def test_other_exceptions_are_not_retried() -> None:
    waits: list[float] = []
    flaky = Flaky(failures=1, exc=KeyError)
    wrapped = retry(times=5, exceptions=(ConnectionError,), sleep=waits.append)(flaky)
    with pytest.raises(KeyError):
        wrapped()
    assert flaky.calls == 1
    assert waits == []


def test_keeps_metadata() -> None:
    @retry(sleep=lambda _: None)
    def fetch_user() -> None:
        """Fetch a user."""

    assert fetch_user.__name__ == "fetch_user"
    assert fetch_user.__doc__ == "Fetch a user."


def test_times_must_be_positive() -> None:
    with pytest.raises(ValueError):
        retry(times=0)


def test_single_attempt() -> None:
    flaky = Flaky(failures=1)
    with pytest.raises(ConnectionError):
        retry(times=1, sleep=lambda _: pytest.fail("should not wait"))(flaky)()
