from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .types import ModelRecord


API_BASE = "https://openrouter.ai/api/v1"
REQUEST_TIMEOUT_SECONDS = 20


class OpenRouterError(RuntimeError):
    pass


def _modalities(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        modality = item.get("type") if isinstance(item, Mapping) else item
        if isinstance(modality, str) and modality not in result:
            result.append(modality)
    return result


def _price_from_pricing(pricing: object, price_type: str) -> str | None:
    if isinstance(pricing, Mapping):
        value = pricing.get(price_type)
        return str(value) if value is not None else None
    if isinstance(pricing, list):
        for item in pricing:
            if not isinstance(item, Mapping) or item.get("type") != price_type:
                continue
            if item.get("unit") not in (None, "token"):
                continue
            value = item.get("cost_usd")
            if value is not None:
                return str(value)
    return None


def _nested_price(modalities: object, price_type: str) -> str | None:
    if not isinstance(modalities, list):
        return None
    for modality in modalities:
        if isinstance(modality, Mapping):
            price = _price_from_pricing(modality.get("pricing"), price_type)
            if price is not None:
                return price
    return None


def _context_length(record: Mapping[str, Any]) -> int | None:
    value = record.get("context_length")
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    inputs = record.get("input_modalities")
    if isinstance(inputs, list):
        for modality in inputs:
            if not isinstance(modality, Mapping):
                continue
            supported = modality.get("supported_inputs")
            if not isinstance(supported, Mapping):
                continue
            maximum = supported.get("max_context_length")
            if isinstance(maximum, Mapping):
                value = maximum.get("value")
                if isinstance(value, int) and not isinstance(value, bool):
                    return value
    return None


def normalize_model(record: Mapping[str, object]) -> ModelRecord:
    if not isinstance(record, Mapping):
        raise OpenRouterError("Malformed model record")
    model_id = record.get("id")
    name = record.get("name")
    if not isinstance(model_id, str) or not model_id or not isinstance(name, str) or not name:
        raise OpenRouterError("Model record is missing a valid id or name")

    input_modalities = record.get("input_modalities")
    output_modalities = record.get("output_modalities")
    root_pricing = record.get("pricing")
    prompt_price = _price_from_pricing(root_pricing, "prompt")
    completion_price = _price_from_pricing(root_pricing, "completion")
    if prompt_price is None:
        prompt_price = _nested_price(input_modalities, "prompt")
    if completion_price is None:
        completion_price = _nested_price(output_modalities, "completion")

    description = record.get("description")
    if not isinstance(description, str):
        description = None
    return {
        "id": model_id,
        "name": name,
        "description": description,
        "context_length": _context_length(record),
        "prompt_price": prompt_price,
        "completion_price": completion_price,
        "input_modalities": _modalities(input_modalities),
        "output_modalities": _modalities(output_modalities),
        "raw_json": json.dumps(record, ensure_ascii=False, separators=(",", ":")),
    }


def _get_json(url: str, api_key: str) -> object:
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OpenRouterError("OpenRouter request failed") from exc
    return payload


def fetch_models(api_key: str) -> list[ModelRecord]:
    payload = _get_json(f"{API_BASE}/models", api_key)
    if not isinstance(payload, Mapping) or not isinstance(payload.get("data"), list):
        raise OpenRouterError("OpenRouter returned a malformed model catalog")
    records = payload["data"]
    if not records:
        raise OpenRouterError("OpenRouter returned an empty model catalog")
    try:
        return [normalize_model(record) for record in records]
    except (OpenRouterError, TypeError) as exc:
        raise OpenRouterError("OpenRouter returned a malformed model catalog") from exc


def fetch_full_description(model_id: str) -> str | None:
    """OpenRouter's API truncates descriptions, so read the full text from the model page."""
    request = Request(
        f"https://openrouter.ai/{quote(model_id, safe='/')}",
        headers={"User-Agent": "price-llm/1.0", "Accept": "text/html"},
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            page = response.read().decode("utf-8")
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError) as exc:
        raise OpenRouterError("OpenRouter request failed") from exc
    for block in re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S
    ):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(data, dict)
            and data.get("@type") == "SoftwareApplication"
            and isinstance(data.get("description"), str)
            and data["description"].strip()
        ):
            return data["description"].strip()
    return None


def fetch_model(api_key: str, model_id: str) -> ModelRecord:
    try:
        author, slug = model_id.split("/", 1)
    except ValueError as exc:
        raise OpenRouterError("Model ID must contain an author and slug") from exc
    if not author or not slug:
        raise OpenRouterError("Model ID must contain an author and slug")

    encoded_author = quote(author, safe="")
    encoded_slug = quote(slug, safe="")
    payload = _get_json(
        f"{API_BASE}/model/{encoded_author}/{encoded_slug}",
        api_key,
    )
    if not isinstance(payload, Mapping) or not isinstance(payload.get("data"), Mapping):
        raise OpenRouterError("OpenRouter returned malformed model details")
    return normalize_model(payload["data"])
