from __future__ import annotations

import json

from price_catalog.storage import replace_catalog


def model(model_id, name, description, prompt_price, completion_price):
    return {
        "id": model_id,
        "name": name,
        "description": description,
        "context_length": 128000,
        "prompt_price": prompt_price,
        "completion_price": completion_price,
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


def test_catalog_renders_prices_and_units(client, app):
    replace_catalog(
        app.config["DATABASE"],
        [model("vendor/vision", "Vision Model", "Image capable", "0.000002", "0.000010")],
        "2025-01-01T00:00:00Z",
    )
    login(client)

    response = client.get("/")

    assert response.status_code == 200
    assert b"Vision Model" in response.data
    assert b"USD / 1M tokens" in response.data
    assert b"$2.00" in response.data
    assert b"$10.00" in response.data


def test_suggestions_use_cached_records_only(client, app, monkeypatch):
    replace_catalog(
        app.config["DATABASE"],
        [model("vendor/vision", "Vision Model", "Image capable", "0.000002", "0.000010")],
        "2025-01-01T00:00:00Z",
    )
    monkeypatch.setattr(
        "price_catalog.routes.fetch_models",
        lambda _key: (_ for _ in ()).throw(AssertionError("unexpected OpenRouter call")),
    )
    login(client)

    response = client.get("/api/suggest?q=image")

    assert response.status_code == 200
    assert response.get_json() == [
        {"id": "vendor/vision", "name": "Vision Model", "description": "Image capable"}
    ]


def test_suggestions_are_limited_to_ten(client, app):
    models = [
        model(f"vendor/model-{index}", f"Matching model {index}", "common term", "1", "2")
        for index in range(12)
    ]
    replace_catalog(app.config["DATABASE"], models, "2025-01-01T00:00:00Z")
    login(client)

    response = client.get("/api/suggest?q=matching")

    assert len(response.get_json()) == 10


def test_suggestions_return_no_results_for_empty_query(client, app):
    replace_catalog(
        app.config["DATABASE"],
        [model("vendor/model", "Model", "description", "1", "2")],
        "2025-01-01T00:00:00Z",
    )
    login(client)

    response = client.get("/api/suggest?q=")

    assert response.status_code == 200
    assert response.get_json() == []


def test_price_filters_are_independent(client, app):
    replace_catalog(
        app.config["DATABASE"],
        [
            model("vendor/cheap", "Cheap input", "", "0.000002", "0.000012"),
            model("vendor/balanced", "Balanced", "", "0.000006", "0.000006"),
            model("vendor/cheap-output", "Cheap output", "", "0.000002", "0.000006"),
        ],
        "2025-01-01T00:00:00Z",
    )
    login(client)

    response = client.get(
        "/api/models?input_min=0.000005&output_max=0.000008"
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()["models"]] == ["vendor/balanced"]
