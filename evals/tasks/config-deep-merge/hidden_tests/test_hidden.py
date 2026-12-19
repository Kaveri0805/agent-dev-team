import copy

from settings.loader import DEFAULTS, load
from settings.merge import deep_merge


def test_nested_merge_keeps_siblings() -> None:
    server = load({"server": {"port": 9000}})["server"]
    assert server["port"] == 9000
    assert server["host"] == "127.0.0.1"
    assert server["tls"] == {"enabled": False, "cert": None}


def test_merge_at_any_depth() -> None:
    tls = load({"server": {"tls": {"enabled": True}}})["server"]["tls"]
    assert tls == {"enabled": True, "cert": None}


def test_no_leak_between_calls() -> None:
    before = copy.deepcopy(DEFAULTS)
    load({"server": {"port": 9000}, "plugins": ["x"]})
    assert load({})["server"]["port"] == 8000
    assert before == DEFAULTS


def test_lists_are_replaced() -> None:
    assert load({"plugins": ["auth"]})["plugins"] == ["auth"]


def test_none_removes_key() -> None:
    result = load({"log_level": None, "server": {"tls": None}})
    assert "log_level" not in result
    assert "tls" not in result["server"]
    assert deep_merge({"a": 1}, {"missing": None}) == {"a": 1}


def test_dict_replaces_non_dict_and_new_keys_added() -> None:
    assert deep_merge({"a": 1}, {"a": {"b": 2}, "c": 3}) == {"a": {"b": 2}, "c": 3}


def test_inputs_untouched_and_not_shared() -> None:
    base = {"x": {"y": [1, 2]}}
    override = {"z": {"w": [3]}}
    result = deep_merge(base, override)
    result["x"]["y"].append(99)
    result["z"]["w"].append(99)
    assert base == {"x": {"y": [1, 2]}}
    assert override == {"z": {"w": [3]}}
