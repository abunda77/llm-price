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
