from __future__ import annotations

from price_catalog.openrouter import OpenRouterError
from price_catalog.storage import get_model, get_refresh_time, replace_catalog


def model(model_id, name):
    return {
        "id": model_id,
        "name": name,
        "description": None,
        "context_length": None,
        "prompt_price": "0.000001",
        "completion_price": "0.000002",
        "input_modalities": ["text"],
        "output_modalities": ["text"],
        "raw_json": "{}",
    }


def login(client):
    response = client.post(
        "/login",
        data={"username": "tester", "password": "test-password"},
    )
    assert response.status_code == 302


def test_first_empty_cache_fetches_once(client, monkeypatch):
    fetched = []

    def fake_fetch(api_key):
        fetched.append(api_key)
        return [model("vendor/new", "New model")]

    monkeypatch.setattr("price_catalog.routes.fetch_models", fake_fetch)
    login(client)

    assert client.get("/").status_code == 200
    assert client.get("/").status_code == 200
    assert fetched == ["test-openrouter-key"]


def test_refresh_updates_models_and_timestamp(client, app, monkeypatch):
    database = app.config["DATABASE"]
    replace_catalog(
        database,
        [model("vendor/old", "Old model")],
        "2025-01-01T00:00:00Z",
    )
    monkeypatch.setattr(
        "price_catalog.routes.fetch_models",
        lambda _api_key: [model("vendor/new", "New model")],
    )
    login(client)

    response = client.post("/refresh")

    assert response.status_code == 302
    assert get_model(database, "vendor/old") is None
    assert get_model(database, "vendor/new")["name"] == "New model"
    assert get_refresh_time(database) != "2025-01-01T00:00:00Z"


def test_refresh_failure_preserves_snapshot(client, app, monkeypatch):
    database = app.config["DATABASE"]
    previous = model("vendor/old", "Old model")
    replace_catalog(database, [previous], "2025-01-01T00:00:00Z")

    def fail(_api_key):
        raise OpenRouterError("OpenRouter request failed")

    monkeypatch.setattr("price_catalog.routes.fetch_models", fail)
    login(client)

    response = client.post("/refresh")

    assert response.status_code == 502
    assert get_model(database, "vendor/old") == previous
    assert get_refresh_time(database) == "2025-01-01T00:00:00Z"


def test_refresh_rejects_malformed_catalog(client, app, monkeypatch):
    database = app.config["DATABASE"]
    previous = model("vendor/old", "Old model")
    replace_catalog(database, [previous], "2025-01-01T00:00:00Z")
    monkeypatch.setattr("price_catalog.routes.fetch_models", lambda _api_key: [])
    login(client)

    response = client.post("/refresh")

    assert response.status_code == 502
    assert get_model(database, "vendor/old") == previous
    assert get_refresh_time(database) == "2025-01-01T00:00:00Z"
