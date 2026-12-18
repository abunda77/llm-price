from __future__ import annotations

import pytest

from price_catalog import create_app
from price_catalog.config import load_config, load_env_file


@pytest.fixture
def required_values():
    return {
        "OPENROUTER_API_KEY": "key-value",
        "APP_USERNAME": "model-user",
        "APP_PASSWORD": "secret-value",
        "APP_SESSION_SECRET": "session-value",
    }


def test_missing_required_environment_values_fail_closed():
    with pytest.raises(ValueError) as error:
        load_config({})

    message = str(error.value)
    assert "OPENROUTER_API_KEY" in message
    assert "APP_USERNAME" in message
    assert "APP_PASSWORD" in message
    assert "APP_SESSION_SECRET" in message
    assert "test-password" not in message


def test_load_config_maps_required_values():
    settings = load_config(
        {
            "OPENROUTER_API_KEY": "key-value",
            "APP_USERNAME": "model-user",
            "APP_PASSWORD": "secret-value",
            "APP_SESSION_SECRET": "session-value",
        }
    )

    assert settings["OPENROUTER_API_KEY"] == "key-value"
    assert settings["APP_USERNAME"] == "model-user"
    assert settings["APP_PASSWORD"] == "secret-value"
    assert settings["SECRET_KEY"] == "session-value"
    assert settings["DATABASE"] == "instance/models.sqlite3"
    assert settings["APP_PORT"] == 5000
    assert settings["SESSION_COOKIE_HTTPONLY"] is True
    assert settings["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_load_config_reads_port_from_environment(required_values):
    settings = load_config({**required_values, "APP_PORT": "8080"})

    assert settings["APP_PORT"] == 8080


def test_load_config_blank_port_falls_back_to_default(required_values):
    settings = load_config({**required_values, "APP_PORT": "  "})

    assert settings["APP_PORT"] == 5000


@pytest.mark.parametrize("raw", ["abc", "0", "65536", "-1", "80.5"])
def test_load_config_rejects_invalid_port(required_values, raw):
    with pytest.raises(ValueError) as error:
        load_config({**required_values, "APP_PORT": raw})

    assert "APP_PORT" in str(error.value)


def test_create_app_uses_test_config(required_app_config):
    app = create_app(required_app_config)

    assert app.testing is True
    assert app.config["DATABASE"] == required_app_config["DATABASE"]
    assert app.secret_key == "test-session-secret"


def test_load_env_file_fills_missing_values_without_overriding_shell(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENROUTER_API_KEY=file-key\n"
        "APP_USERNAME=file-user\n"
        "APP_PASSWORD=file-password\n"
        "APP_SESSION_SECRET=file-session-secret\n"
        "DATABASE=file.sqlite3\n"
        "APP_PORT=5055\n",
        encoding="utf-8",
    )
    environ = {"APP_USERNAME": "shell-user"}

    load_env_file(env_file, environ)

    assert environ == {
        "APP_USERNAME": "shell-user",
        "OPENROUTER_API_KEY": "file-key",
        "APP_PASSWORD": "file-password",
        "APP_SESSION_SECRET": "file-session-secret",
        "DATABASE": "file.sqlite3",
        "APP_PORT": "5055",
    }
