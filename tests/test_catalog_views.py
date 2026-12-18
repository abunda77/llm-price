from __future__ import annotations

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
        "/api/models?input_min=5&output_max=8"
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()["models"]] == ["vendor/balanced"]


def test_models_api_paginates_results_and_reports_totals(client, app):
    models = [
        model(f"vendor/model-{index:02d}", f"Model {index:02d}", "", "0.000001", "0.000002")
        for index in range(1, 31)
    ]
    replace_catalog(app.config["DATABASE"], models, "2025-01-01T00:00:00Z")
    login(client)

    response = client.get("/api/models")
    data = response.get_json()

    assert response.status_code == 200
    assert data["total"] == 30
    assert data["page"] == 1
    assert data["pages"] == 2
    assert data["per_page"] == 25
    assert len(data["models"]) == 25
    assert data["models"][0]["name"] == "Model 01"
    assert data["models"][-1]["name"] == "Model 25"

    second = client.get("/api/models?page=2").get_json()
    assert second["page"] == 2
    assert len(second["models"]) == 5
    assert second["models"][0]["name"] == "Model 26"
    assert second["models"][-1]["name"] == "Model 30"


def test_catalog_renders_only_current_page(client, app):
    models = [
        model(f"vendor/model-{index:02d}", f"Model {index:02d}", "", "0.000001", "0.000002")
        for index in range(1, 31)
    ]
    replace_catalog(app.config["DATABASE"], models, "2025-01-01T00:00:00Z")
    login(client)

    first_page = client.get("/")
    assert first_page.status_code == 200
    assert first_page.data.count(b'<tr data-model-id="') == 25
    assert b"Model 01" in first_page.data
    assert b"Model 26" not in first_page.data
    assert b"Halaman 1 dari 2" in first_page.data

    second_page = client.get("/?page=2")
    assert second_page.status_code == 200
    assert second_page.data.count(b'<tr data-model-id="') == 5
    assert b"Model 26" in second_page.data
    assert b"Model 01" not in second_page.data
    assert b"Halaman 2 dari 2" in second_page.data


def test_paginated_search_applies_query_and_page(client, app):
    models = [
        model(f"vendor/match-{index:02d}", f"Matching {index:02d}", "common term", "0.000001", "0.000002")
        for index in range(1, 31)
    ]
    models.extend(
        model(f"vendor/other-{index:02d}", f"Other {index:02d}", "different term", "0.000001", "0.000002")
        for index in range(1, 4)
    )
    replace_catalog(app.config["DATABASE"], models, "2025-01-01T00:00:00Z")
    login(client)

    response = client.get("/api/models?q=matching&page=2")
    data = response.get_json()

    assert response.status_code == 200
    assert data["total"] == 30
    assert data["pages"] == 2
    assert data["page"] == 2
    assert len(data["models"]) == 5
    assert all(item["name"].startswith("Matching") for item in data["models"])


def test_invalid_or_out_of_range_page_is_clamped(client, app):
    models = [
        model(f"vendor/model-{index:02d}", f"Model {index:02d}", "", "0.000001", "0.000002")
        for index in range(1, 31)
    ]
    replace_catalog(app.config["DATABASE"], models, "2025-01-01T00:00:00Z")
    login(client)

    for requested_page in ("0", "-2", "abc"):
        data = client.get(f"/api/models?page={requested_page}").get_json()
        assert data["page"] == 1
        assert len(data["models"]) == 25

    clamped = client.get("/api/models?page=999").get_json()
    assert clamped["page"] == 2
    assert len(clamped["models"]) == 5


def test_empty_catalog_reports_single_page(client, app):
    replace_catalog(app.config["DATABASE"], [], "2025-01-01T00:00:00Z")
    login(client)

    data = client.get("/api/models").get_json()

    assert data == {
        "models": [],
        "page": 1,
        "pages": 1,
        "total": 0,
        "per_page": 25,
        "refreshed_at": "2025-01-01T00:00:00Z",
    }
