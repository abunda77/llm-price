from __future__ import annotations

import json

import pytest

from price_catalog.openrouter import OpenRouterError, fetch_model, fetch_models, normalize_model


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_normalize_legacy_and_current_model_shapes():
    legacy = normalize_model(
        {
            "id": "vendor/legacy",
            "name": "Legacy Model",
            "context_length": 64000,
            "input_modalities": ["text", "image"],
            "output_modalities": ["text"],
            "pricing": {"prompt": "0.000002", "completion": "0.000008"},
        }
    )
    current = normalize_model(
        {
            "id": "vendor/current",
            "name": "Current Model",
            "context_length": 128000,
            "input_modalities": [
                {
                    "type": "text",
                    "pricing": [
                        {"type": "prompt", "unit": "token", "cost_usd": "0.000003"}
                    ],
                },
                {"type": "image"},
            ],
            "output_modalities": [
                {
                    "type": "text",
                    "pricing": [
                        {"type": "completion", "unit": "token", "cost_usd": "0.000009"}
                    ],
                }
            ],
            "pricing": [{"type": "web_search", "unit": "search", "cost_usd": "0.01"}],
        }
    )

    assert legacy["input_modalities"] == ["text", "image"]
    assert legacy["output_modalities"] == ["text"]
    assert legacy["prompt_price"] == "0.000002"
    assert legacy["completion_price"] == "0.000008"
    assert current["input_modalities"] == ["text", "image"]
    assert current["output_modalities"] == ["text"]
    assert current["prompt_price"] == "0.000003"
    assert current["completion_price"] == "0.000009"
    assert current["context_length"] == 128000


def test_missing_price_is_none_not_zero():
    result = normalize_model({"id": "vendor/no-price", "name": "No price"})

    assert result["prompt_price"] is None
    assert result["completion_price"] is None
    assert result["input_modalities"] == []
    assert result["output_modalities"] == []


def test_fetch_models_uses_server_api_key(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return FakeResponse(
            {
                "data": [
                    {"id": "vendor/model", "name": "Model", "pricing": {"prompt": "1", "completion": "2"}}
                ]
            }
        )

    monkeypatch.setattr("price_catalog.openrouter.urlopen", fake_urlopen)

    models = fetch_models("private-key")

    assert captured["url"] == "https://openrouter.ai/api/v1/models"
    assert captured["authorization"] == "Bearer private-key"
    assert captured["timeout"] > 0
    assert [model["id"] for model in models] == ["vendor/model"]


def test_fetch_model_encodes_author_and_slug(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        return FakeResponse({"data": {"id": "author name/model name", "name": "Model"}})

    monkeypatch.setattr("price_catalog.openrouter.urlopen", fake_urlopen)

    result = fetch_model("private-key", "author name/model name")

    assert captured["url"] == "https://openrouter.ai/api/v1/model/author%20name/model%20name"
    assert result["id"] == "author name/model name"
