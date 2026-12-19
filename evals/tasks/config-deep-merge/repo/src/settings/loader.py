from typing import Any

from settings.merge import deep_merge

DEFAULTS: dict[str, Any] = {
    "server": {"host": "127.0.0.1", "port": 8000, "tls": {"enabled": False, "cert": None}},
    "log_level": "info",
    "plugins": ["core"],
}


def load(user: dict[str, Any]) -> dict[str, Any]:
    """Defaults with the user's settings applied on top."""
    return deep_merge(DEFAULTS, user)
