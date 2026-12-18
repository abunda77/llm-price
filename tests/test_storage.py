from __future__ import annotations

import sqlite3
from decimal import Decimal

import pytest

from price_catalog.storage import (
    cache_model,
    get_model,
    get_refresh_time,
    init_db,
    query_models,
    replace_catalog,
)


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


def test_replace_catalog_is_atomic(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    init_db(database)
    original = model("vendor/original", "Original", "old record", "0.1", "0.2")
    replace_catalog(database, [original], "2025-01-01T00:00:00Z")

    duplicate = model("vendor/duplicate", "Duplicate", "duplicate", "0.3", "0.4")
    with pytest.raises(sqlite3.IntegrityError):
        replace_catalog(
            database,
            [duplicate, duplicate],
            "2025-02-01T00:00:00Z",
        )

    assert get_model(database, "vendor/original") == original
    assert get_model(database, "vendor/duplicate") is None
    assert get_refresh_time(database) == "2025-01-01T00:00:00Z"


def test_cache_model_does_not_change_catalog_refresh_time(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    init_db(database)
    replace_catalog(
        database,
        [model("vendor/listed", "Listed", "from catalog", "0.1", "0.2")],
        "2025-01-01T00:00:00Z",
    )
    detail = model("vendor/detail", "Detail", "from detail endpoint", "0.3", "0.4")

    cache_model(database, detail)

    assert get_model(database, "vendor/detail") == detail
    assert get_refresh_time(database) == "2025-01-01T00:00:00Z"


def test_query_models_applies_keyword_and_price_filters(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    init_db(database)
    replace_catalog(
        database,
        [
            model("vendor/text", "Text model", "plain text", "0.000002", "0.000020"),
            model("vendor/vision", "Vision model", "image capable", "0.000006", "0.000010"),
        ],
        "2025-01-01T00:00:00Z",
    )

    results = query_models(
        database,
        query="IMAGE",
        input_min=Decimal("0.000005"),
        output_max=Decimal("0.000010"),
    )

    assert [record["id"] for record in results] == ["vendor/vision"]
