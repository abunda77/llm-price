from __future__ import annotations

from typing import TypedDict


class ModelRecord(TypedDict):
    id: str
    name: str
    description: str | None
    context_length: int | None
    prompt_price: str | None
    completion_price: str | None
    input_modalities: list[str]
    output_modalities: list[str]
    raw_json: str


class KiePriceRecord(TypedDict):
    model_id: str
    model_name: str
    variant: str
    interface_type: str
    provider: str
    usd_price: str
    credit_price: str
    credit_unit: str
    canonical_unit: str
    discount_rate: str | None
    fal_price: str | None
    anchor: str
    raw_json: str
