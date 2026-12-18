from __future__ import annotations

import pytest


@pytest.fixture
def required_app_config(tmp_path):
    return {
        "TESTING": True,
        "SECRET_KEY": "test-session-secret",
        "OPENROUTER_API_KEY": "test-openrouter-key",
        "APP_USERNAME": "tester",
        "APP_PASSWORD": "test-password",
        "DATABASE": str(tmp_path / "models.sqlite3"),
    }
