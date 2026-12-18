from __future__ import annotations

from collections.abc import Mapping


_REQUIRED_ENV = (
    "OPENROUTER_API_KEY",
    "APP_USERNAME",
    "APP_PASSWORD",
    "APP_SESSION_SECRET",
)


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
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": environ.get("SESSION_COOKIE_SECURE", "").lower()
        in {"1", "true", "yes"},
    }
