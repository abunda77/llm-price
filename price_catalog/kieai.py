from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .types import KiePriceRecord

ENDPOINT = "https://api.kie.ai/client/v1/model-pricing/page"
REQUEST_TIMEOUT_SECONDS = 20
MAX_PAGE_SIZE = 100


class KieAiError(RuntimeError):
    pass


def canonical_unit(unit: str) -> str:
    normalized = re.sub(r"\s+", " ", unit).strip().lower()
    return normalized.replace("per 1m tokens", "per million tokens")


def split_description(description: str) -> tuple[str, str]:
    parts = [part.strip() for part in description.split(",")]
    name = parts[0] if parts else ""
    variant = ", ".join(part for part in parts[1:] if part)
    return name, variant


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "model"


def _decimals(value: Any, field: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise KieAiError(f"Kie.ai record has invalid {field}")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise KieAiError(f"Kie.ai record has invalid {field}") from exc
    if not amount.is_finite():
        raise KieAiError(f"Kie.ai record has invalid {field}")
    return amount


def _text(record: Mapping[str, Any], field: str) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise KieAiError(f"Kie.ai record is missing {field}")
    return value.strip()


def _provider(record: Mapping[str, Any]) -> str:
    value = record.get("provider")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise KieAiError("Kie.ai record has invalid provider")
    return value.strip()


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_prices(records: Sequence[object]) -> list[KiePriceRecord]:
    prepared: list[tuple[str, str, Mapping[str, Any]]] = []
    for item in records:
        if not isinstance(item, Mapping):
            raise KieAiError("Kie.ai returned a malformed price record")
        description = _text(item, "modelDescription")
        name, variant = split_description(description)
        if not name:
            raise KieAiError("Kie.ai record is missing a model name")
        _decimals(item.get("usdPrice"), "usdPrice")
        _decimals(item.get("creditPrice"), "creditPrice")
        prepared.append((name.casefold(), name, item))

    names = {key: name for key, name, _ in prepared}
    slugs: Counter[str] = Counter()
    model_ids: dict[str, str] = {}
    for key in sorted(names):
        base = slugify(names[key])
        slugs[base] += 1
        model_ids[key] = base if slugs[base] == 1 else f"{base}-{slugs[base]}"

    rows: list[KiePriceRecord] = []
    for key, name, item in prepared:
        _, variant = split_description(_text(item, "modelDescription"))
        unit = _text(item, "creditUnit")
        rows.append(
            {
                "model_id": model_ids[key],
                "model_name": name,
                "variant": variant,
                "interface_type": _text(item, "interfaceType"),
                "provider": _provider(item),
                "usd_price": str(item.get("usdPrice")).strip(),
                "credit_price": str(item.get("creditPrice")).strip(),
                "credit_unit": unit,
                "canonical_unit": canonical_unit(unit),
                "discount_rate": _optional_text(item.get("discountRate")),
                "fal_price": _optional_text(item.get("falPrice")),
                "anchor": _text(item, "anchor"),
                "raw_json": json.dumps(item, ensure_ascii=False, separators=(",", ":")),
            }
        )
    return rows


def _post_json(body: Mapping[str, Any]) -> object:
    request = Request(
        ENDPOINT,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise KieAiError("Kie.ai request failed") from exc


def fetch_prices(page_size: int = MAX_PAGE_SIZE) -> list[KiePriceRecord]:
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise ValueError("Kie.ai page size must be between 1 and 100")
    records: list[object] = []
    pages = 1
    page_num = 1
    while page_num <= pages:
        payload = _post_json({"pageNum": page_num, "pageSize": page_size})
        if not isinstance(payload, Mapping) or payload.get("code") != 200:
            raise KieAiError("Kie.ai returned an error response")
        data = payload.get("data")
        if not isinstance(data, Mapping) or not isinstance(data.get("records"), list):
            raise KieAiError("Kie.ai returned a malformed price list")
        records.extend(data["records"])
        total_pages = data.get("pages")
        if isinstance(total_pages, int) and total_pages > 0:
            pages = total_pages
        else:
            pages = page_num
        page_num += 1
    if not records:
        raise KieAiError("Kie.ai returned an empty price list")
    return normalize_prices(records)
