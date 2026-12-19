from resilience import retry


def test_returns_value_on_success() -> None:
    @retry(sleep=lambda _: None)
    def ok() -> int:
        return 42

    assert ok() == 42
