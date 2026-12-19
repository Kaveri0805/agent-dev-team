from settings.loader import load


def test_top_level_override() -> None:
    assert load({"log_level": "debug"})["log_level"] == "debug"
