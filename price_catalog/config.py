from __future__ import annotations

import os
from collections.abc import Mapping, MutableMapping
from pathlib import Path

from dotenv import dotenv_values


_REQUIRED_ENV = (
    "OPENROUTER_API_KEY",
    "APP_USERNAME",
    "APP_PASSWORD",
    "APP_SESSION_SECRET",
)


DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_PORT = 5000


def _port(environ: Mapping[str, str]) -> int:
    """Read APP_PORT, defaulting to 5000 and failing on nonsense."""
    raw = environ.get("APP_PORT", "").strip()
    if not raw:
        return DEFAULT_PORT
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError(
            f"APP_PORT must be an integer between 1 and 65535, got {raw!r}"
        ) from exc
    if not 1 <= port <= 65535:
        raise ValueError(
            f"APP_PORT must be an integer between 1 and 65535, got {raw!r}"
        )
    return port


def load_env_file(
    path: Path | None = None,
    environ: MutableMapping[str, str] | None = None,
) -> None:
    """Load missing settings from a local .env without overriding shell values."""
    env_path = path or DEFAULT_ENV_FILE
    if not env_path.is_file():
        return
    target = os.environ if environ is None else environ
    for name, value in dotenv_values(env_path, encoding="utf-8").items():
        if value is not None and name not in target:
            target[name] = value


def load_config(environ: Mapping[str, str]) -> dict[str, object]:
    """Map required environment variables to Flask configuration values."""
    missing = [name for name in _REQUIRED_ENV if not environ.get(name, "").strip()]
    if missing:
        raise ValueError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    return {
        "OPENROUTER_API_KEY": environ["OPENROUTER_API_KEY"],
        "APP_USERNAME": environ["APP_USERNAME"],
        "APP_PASSWORD": environ["APP_PASSWORD"],
        "SECRET_KEY": environ["APP_SESSION_SECRET"],
        "DATABASE": environ.get("DATABASE", "instance/models.sqlite3"),
        "APP_PORT": _port(environ),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": environ.get("SESSION_COOKIE_SECURE", "").lower()
        in {"1", "true", "yes"},
    }
