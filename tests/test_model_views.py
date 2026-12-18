from __future__ import annotations

from price_catalog.storage import replace_catalog


def model(model_id, name, description="A model", modalities=None):
    modalities = modalities or ["text"]
    return {
        "id": model_id,
        "name": name,
        "description": description,
        "context_length": 128000,
        "prompt_price": "0.000002",
        "completion_price": "0.000010",
        "input_modalities": modalities,
        "output_modalities": ["text"],
        "raw_json": "{}",
    }


def login(client):
    response = client.post(
        "/login",
        data={"username": "tester", "password": "test-password"},
    )
    assert response.status_code == 302


def test_detail_shows_modalities_and_metadata(client, app):
    record = model("vendor/vision", "Vision Model", "Accepts images", ["text", "image"])
    replace_catalog(app.config["DATABASE"], [record], "2025-01-01T00:00:00Z")
    login(client)

    response = client.get("/api/models/vendor/vision")

    assert response.status_code == 200
    assert response.get_json() == {
        "id": "vendor/vision",
        "name": "Vision Model",
        "description": "Accepts images",
        "context_length": 128000,
        "prompt_price": "0.000002",
        "completion_price": "0.000010",
        "input_modalities": ["text", "image"],
        "output_modalities": ["text"],
    }


def test_detail_fallback_is_cached_for_next_view(client, app, monkeypatch):
    record = model("vendor/from-detail", "Detail Model", "Fetched once", ["text", "audio"])
    calls = []

    def fetch(api_key, model_id):
        calls.append((api_key, model_id))
        return record

    monkeypatch.setattr("price_catalog.routes.fetch_model", fetch)
    login(client)

    first = client.get("/api/models/vendor/from-detail")
    second = client.get("/api/models/vendor/from-detail")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.get_json()["input_modalities"] == ["text", "audio"]
    assert calls == [("test-openrouter-key", "vendor/from-detail")]


def test_untrusted_model_description_is_escaped(client, app):
    record = model("vendor/untrusted", "Untrusted", "<script>alert(1)</script>")
    replace_catalog(app.config["DATABASE"], [record], "2025-01-01T00:00:00Z")
    login(client)

    response = client.get("/")

    assert response.status_code == 200
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in response.data
    assert b"<script>alert(1)</script>" not in response.data


def test_compare_returns_two_distinct_cached_models(client, app):
    first = model("vendor/first", "First", modalities=["text", "image"])
    second = model("vendor/second", "Second", modalities=["text", "audio"])
    replace_catalog(app.config["DATABASE"], [first, second], "2025-01-01T00:00:00Z")
    login(client)

    response = client.get(
        "/api/compare?model_id=vendor%2Ffirst&model_id=vendor%2Fsecond"
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()["models"]] == [
        "vendor/first",
        "vendor/second",
    ]


def test_compare_requires_two_distinct_cached_models(client, app):
    replace_catalog(
        app.config["DATABASE"],
        [model("vendor/one", "One"), model("vendor/two", "Two")],
        "2025-01-01T00:00:00Z",
    )
    login(client)
    invalid_queries = [
        "/api/compare",
        "/api/compare?model_id=vendor%2Fone",
        "/api/compare?model_id=vendor%2Fone&model_id=vendor%2Fone",
        "/api/compare?model_id=vendor%2Fone&model_id=vendor%2Fmissing",
        "/api/compare?model_id=vendor%2Fone&model_id=vendor%2Ftwo&model_id=vendor%2Fone",
    ]

    for query in invalid_queries:
        response = client.get(query)
        assert response.status_code == 400, query
