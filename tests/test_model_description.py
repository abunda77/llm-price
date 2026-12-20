from __future__ import annotations

import json

from price_catalog.openrouter import fetch_full_description
from price_catalog.routes import model_detail
from price_catalog.storage import get_model, replace_catalog

FULL = "A complete description that does not end with an ellipsis."


class FakePage:
    def __init__(self, html):
        self.html = html

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.html.encode("utf-8")


def model_page(description):
    block = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "url": "https://openrouter.ai/vendor/truncated",
        "description": description,
    }
    return f"<html><script type=\"application/ld+json\">{json.dumps(block)}</script></html>"


def record(description):
    return {
        "id": "vendor/truncated",
        "name": "Truncated Model",
        "description": description,
        "context_length": 128000,
        "prompt_price": "0.000002",
        "completion_price": "0.000010",
        "input_modalities": ["text"],
        "output_modalities": ["text"],
        "raw_json": "{}",
    }


def test_fetch_full_description_reads_json_ld(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        return FakePage(model_page(FULL))

    monkeypatch.setattr("price_catalog.openrouter.urlopen", fake_urlopen)

    assert fetch_full_description("vendor/truncated") == FULL
    assert captured["url"] == "https://openrouter.ai/vendor/truncated"


def test_detail_replaces_truncated_description_and_caches_it(client, app, monkeypatch):
    replace_catalog(app.config["DATABASE"], [record("Short start...")], "2025-01-01T00:00:00Z")
    client.post("/login", data={"username": "tester", "password": "test-password"})
    calls = []
    monkeypatch.setattr(
        "price_catalog.routes.fetch_full_description",
        lambda model_id: calls.append(model_id) or FULL,
    )

    response = client.get("/api/models/vendor/truncated")

    assert response.status_code == 200
    assert response.get_json()["description"] == FULL
    assert calls == ["vendor/truncated"]
    assert get_model(app.config["DATABASE"], "vendor/truncated")["description"] == FULL
