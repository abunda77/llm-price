from __future__ import annotations

from price_catalog.kieai import KieAiError
from price_catalog.storage import replace_kie_prices


def price(model_id="kling-4-5-preview", model_name="Kling 4.5 preview", variant="text-to-video, 480P",
          interface_type="video", provider="Kling", usd_price="0.044", credit_price="8.8",
          credit_unit="per second", canonical_unit="per second", anchor="https://kie.ai/kling-4-5"):
    return {
        "model_id": model_id,
        "model_name": model_name,
        "variant": variant,
        "interface_type": interface_type,
        "provider": provider,
        "usd_price": usd_price,
        "credit_price": credit_price,
        "credit_unit": credit_unit,
        "canonical_unit": canonical_unit,
        "discount_rate": None,
        "fal_price": None,
        "anchor": anchor,
        "raw_json": "{}",
    }


def seed(app, rows, refreshed_at="2026-01-01T00:00:00Z"):
    replace_kie_prices(app.config["DATABASE"], rows, refreshed_at)


def login(client):
    response = client.post(
        "/login",
        data={"username": "tester", "password": "test-password"},
    )
    assert response.status_code == 302


def test_kie_page_requires_login(client):
    response = client.get("/kie")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_kie_page_renders_model_price_and_unit(client, app):
    seed(app, [price()])
    login(client)

    response = client.get("/kie")

    assert response.status_code == 200
    assert b"Kling 4.5 preview" in response.data
    assert b"0.044" in response.data
    assert b"per second" in response.data
    assert b"Kie.ai" in response.data


def test_kie_page_fetches_once_when_cache_empty(client, app, monkeypatch):
    fetched = []

    def fake_fetch():
        fetched.append(True)
        return [price()]

    monkeypatch.setattr("price_catalog.kie_routes.fetch_prices", fake_fetch)
    login(client)

    assert client.get("/kie").status_code == 200
    assert client.get("/kie").status_code == 200
    assert fetched == [True]


def test_kie_refresh_updates_rows_and_timestamp(client, app, monkeypatch):
    from price_catalog.storage import get_kie_model, get_kie_refresh_time

    seed(app, [price()], "2026-01-01T00:00:00Z")
    monkeypatch.setattr(
        "price_catalog.kie_routes.fetch_prices",
        lambda: [price(model_id="new-model", model_name="New Model")],
    )
    login(client)

    response = client.post("/kie/refresh")

    assert response.status_code == 302
    assert get_kie_model(app.config["DATABASE"], "kling-4-5-preview") is None
    assert get_kie_model(app.config["DATABASE"], "new-model")["name"] == "New Model"
    assert get_kie_refresh_time(app.config["DATABASE"]) != "2026-01-01T00:00:00Z"


def test_kie_refresh_failure_preserves_snapshot(client, app, monkeypatch):
    from price_catalog.storage import get_kie_model, get_kie_refresh_time

    seed(app, [price()], "2026-01-01T00:00:00Z")

    def fail():
        raise KieAiError("Kie.ai request failed")

    monkeypatch.setattr("price_catalog.kie_routes.fetch_prices", fail)
    login(client)

    response = client.post("/kie/refresh")

    assert response.status_code == 502
    assert get_kie_model(app.config["DATABASE"], "kling-4-5-preview") is not None
    assert get_kie_refresh_time(app.config["DATABASE"]) == "2026-01-01T00:00:00Z"


def test_kie_models_api_filters_and_reports_pagination(client, app):
    seed(
        app,
        [
            price(),
            price(
                model_id="seedream-5-5",
                model_name="Seedream 5.5",
                interface_type="image",
                provider="ByteDance",
                canonical_unit="per image",
                credit_unit="per image",
                usd_price="0.03",
            ),
        ],
    )
    login(client)

    response = client.get("/kie/api/models?interface_type=image")

    assert response.status_code == 200
    payload = response.get_json()
    assert [model["id"] for model in payload["models"]] == ["seedream-5-5"]
    assert payload["total"] == 1
    assert payload["page"] == 1
    assert payload["refreshed_at"] == "2026-01-01T00:00:00Z"
    assert payload["models"][0]["lowest"] == [{"usd_price": "0.03", "unit": "per image"}]


def test_kie_models_api_rejects_invalid_price(client, app):
    seed(app, [price()])
    login(client)

    response = client.get("/kie/api/models?price_min=abc")

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_kie_detail_returns_variants_from_cache(client, app):
    seed(
        app,
        [
            price(variant="text-to-video, 480P", usd_price="0.044"),
            price(variant="text-to-video, 1080P", usd_price="0.177"),
        ],
    )
    login(client)

    response = client.get("/kie/api/models/kling-4-5-preview")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["name"] == "Kling 4.5 preview"
    assert len(payload["variants"]) == 2


def test_kie_detail_returns_404_for_unknown_model(client, app):
    seed(app, [price()])
    login(client)

    response = client.get("/kie/api/models/nope")

    assert response.status_code == 404


def test_kie_compare_requires_two_distinct_cached_models(client, app):
    seed(app, [price()])
    login(client)

    assert client.get("/kie/api/compare?model_id=kling-4-5-preview").status_code == 400
    assert (
        client.get("/kie/api/compare?model_id=kling-4-5-preview&model_id=kling-4-5-preview")
        .status_code
        == 400
    )
    assert (
        client.get("/kie/api/compare?model_id=kling-4-5-preview&model_id=missing").status_code
        == 400
    )


def test_kie_suggest_uses_cache_only(client, app, monkeypatch):
    seed(app, [price()])
    monkeypatch.setattr(
        "price_catalog.kieai.fetch_prices",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected fetch")),
    )
    login(client)

    response = client.get("/kie/api/suggest?q=kling")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload[0]["id"] == "kling-4-5-preview"
    assert payload[0]["name"] == "Kling 4.5 preview"
