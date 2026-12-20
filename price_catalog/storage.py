from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from collections.abc import Mapping
from typing import Iterator, Sequence

from .types import ModelRecord


@contextmanager
def _connection(database: str) -> Iterator[sqlite3.Connection]:
    if database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


def init_db(database: str) -> None:
    with _connection(database) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS models (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                context_length INTEGER,
                prompt_price TEXT,
                completion_price TEXT,
                input_modalities TEXT NOT NULL,
                output_modalities TEXT NOT NULL,
                raw_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS catalog_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                refreshed_at TEXT
            );
            """
        )


def _model_values(model: ModelRecord) -> tuple[object, ...]:
    return (
        model["id"],
        model["name"],
        model["description"],
        model["context_length"],
        model["prompt_price"],
        model["completion_price"],
        json.dumps(model["input_modalities"]),
        json.dumps(model["output_modalities"]),
        model["raw_json"],
    )


_INSERT_MODEL = """
    INSERT INTO models (
        id, name, description, context_length, prompt_price, completion_price,
        input_modalities, output_modalities, raw_json
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def replace_catalog(
    database: str,
    models: Sequence[ModelRecord],
    refreshed_at: str,
) -> None:
    with _connection(database) as connection:
        try:
            connection.execute("BEGIN")
            connection.execute("DELETE FROM models")
            connection.executemany(_INSERT_MODEL, [_model_values(model) for model in models])
            connection.execute(
                """INSERT INTO catalog_state (id, refreshed_at) VALUES (1, ?)
                   ON CONFLICT(id) DO UPDATE SET refreshed_at = excluded.refreshed_at""",
                (refreshed_at,),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def cache_model(database: str, model: ModelRecord) -> None:
    with _connection(database) as connection:
        try:
            connection.execute("BEGIN")
            connection.execute(
                """INSERT INTO models (
                       id, name, description, context_length, prompt_price,
                       completion_price, input_modalities, output_modalities, raw_json
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       name = excluded.name,
                       description = excluded.description,
                       context_length = excluded.context_length,
                       prompt_price = excluded.prompt_price,
                       completion_price = excluded.completion_price,
                       input_modalities = excluded.input_modalities,
                       output_modalities = excluded.output_modalities,
                       raw_json = excluded.raw_json""",
                _model_values(model),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def _decode_model(row: sqlite3.Row) -> ModelRecord:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "context_length": row["context_length"],
        "prompt_price": row["prompt_price"],
        "completion_price": row["completion_price"],
        "input_modalities": json.loads(row["input_modalities"]),
        "output_modalities": json.loads(row["output_modalities"]),
        "raw_json": row["raw_json"],
    }


def get_model(database: str, model_id: str) -> ModelRecord | None:
    with _connection(database) as connection:
        row = connection.execute("SELECT * FROM models WHERE id = ?", (model_id,)).fetchone()
    return _decode_model(row) if row is not None else None


def get_refresh_time(database: str) -> str | None:
    with _connection(database) as connection:
        row = connection.execute(
            "SELECT refreshed_at FROM catalog_state WHERE id = 1"
        ).fetchone()
    return row["refreshed_at"] if row is not None else None


def _matches_price(price: str | None, low: Decimal | None, high: Decimal | None) -> bool:
    if low is None and high is None:
        return True
    if price is None:
        return False
    try:
        value = Decimal(price)
    except InvalidOperation:
        return False
    return (low is None or value >= low) and (high is None or value <= high)


def query_models(
    database: str,
    query: str = "",
    input_min: Decimal | None = None,
    input_max: Decimal | None = None,
    output_min: Decimal | None = None,
    output_max: Decimal | None = None,
) -> list[ModelRecord]:
    with _connection(database) as connection:
        rows = connection.execute(
            """SELECT * FROM models
               WHERE id LIKE ? ESCAPE '\\' COLLATE NOCASE
                  OR name LIKE ? ESCAPE '\\' COLLATE NOCASE
                  OR COALESCE(description, '') LIKE ? ESCAPE '\\' COLLATE NOCASE
               ORDER BY name COLLATE NOCASE, id""",
            tuple(
                "%"
                + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                + "%"
                for _ in range(3)
            ),
        ).fetchall()

    models = [_decode_model(row) for row in rows]
    return [
        model
        for model in models
        if _matches_price(model["prompt_price"], input_min, input_max)
        and _matches_price(model["completion_price"], output_min, output_max)
    ]


KIE_SCHEMA = """
CREATE TABLE IF NOT EXISTS kie_prices (
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    variant TEXT NOT NULL,
    interface_type TEXT NOT NULL,
    provider TEXT NOT NULL,
    usd_price TEXT NOT NULL,
    credit_price TEXT NOT NULL,
    credit_unit TEXT NOT NULL,
    canonical_unit TEXT NOT NULL,
    discount_rate TEXT,
    fal_price TEXT,
    anchor TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    PRIMARY KEY (model_id, variant, anchor)
);
CREATE TABLE IF NOT EXISTS kie_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    refreshed_at TEXT
);
"""

_KIE_COLUMNS = (
    "model_id, model_name, variant, interface_type, provider, usd_price, credit_price, "
    "credit_unit, canonical_unit, discount_rate, fal_price, anchor, raw_json"
)

_INSERT_KIE = f"INSERT INTO kie_prices ({_KIE_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"


def _kie_values(price: Mapping[str, object]) -> tuple[object, ...]:
    missing = [field for field in _KIE_COLUMNS.split(", ") if field not in price]
    if missing:
        raise TypeError("Kie.ai price row is missing: " + ", ".join(missing))
    return tuple(price[field] for field in (
        "model_id", "model_name", "variant", "interface_type", "provider", "usd_price",
        "credit_price", "credit_unit", "canonical_unit", "discount_rate", "fal_price",
        "anchor", "raw_json",
    ))


def ensure_kie_tables(database: str) -> None:
    with _connection(database) as connection:
        connection.executescript(KIE_SCHEMA)


def replace_kie_prices(
    database: str,
    prices: Sequence[Mapping[str, object]],
    refreshed_at: str,
) -> None:
    ensure_kie_tables(database)
    with _connection(database) as connection:
        try:
            connection.execute("BEGIN")
            connection.execute("DELETE FROM kie_prices")
            connection.executemany(_INSERT_KIE, [_kie_values(price) for price in prices])
            connection.execute(
                """INSERT INTO kie_state (id, refreshed_at) VALUES (1, ?)
                   ON CONFLICT(id) DO UPDATE SET refreshed_at = excluded.refreshed_at""",
                (refreshed_at,),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def _kie_row(row: sqlite3.Row) -> dict:
    return {
        "model_id": row["model_id"],
        "model_name": row["model_name"],
        "variant": row["variant"],
        "interface_type": row["interface_type"],
        "provider": row["provider"],
        "usd_price": row["usd_price"],
        "credit_price": row["credit_price"],
        "credit_unit": row["credit_unit"],
        "canonical_unit": row["canonical_unit"],
        "discount_rate": row["discount_rate"],
        "fal_price": row["fal_price"],
        "anchor": row["anchor"],
    }


def _kie_variants(database: str, model_id: str) -> list[dict]:
    with _connection(database) as connection:
        rows = connection.execute(
            f"SELECT {_KIE_COLUMNS} FROM kie_prices WHERE model_id = ? "
            "ORDER BY anchor, variant",
            (model_id,),
        ).fetchall()
    return [_kie_row(row) for row in rows]


def _kie_group(variants: list[dict]) -> dict:
    lowest: dict[str, Decimal] = {}
    units: set[str] = set()
    types: list[str] = []
    for variant in variants:
        unit = variant["canonical_unit"]
        units.add(unit)
        if variant["interface_type"] not in types:
            types.append(variant["interface_type"])
        price = Decimal(variant["usd_price"])
        if unit not in lowest or price < lowest[unit]:
            lowest[unit] = price
    lowest_rows = [
        {"usd_price": str(lowest[unit]), "unit": unit} for unit in sorted(lowest)
    ]
    return {
        "id": variants[0]["model_id"],
        "name": variants[0]["model_name"],
        "provider": variants[0]["provider"],
        "types": types,
        "units": sorted(units),
        "lowest": lowest_rows,
        "cheapest_price": str(min(lowest.values())) if lowest else None,
        "variant_count": len(variants),
    }


def query_kie_models(
    database: str,
    *,
    query: str = "",
    interface_type: str = "",
    provider: str = "",
    unit: str = "",
    price_min: Decimal | None = None,
    price_max: Decimal | None = None,
    sort: str = "name",
) -> list[dict]:
    try:
        with _connection(database) as connection:
            rows = connection.execute(
                f"SELECT {_KIE_COLUMNS} FROM kie_prices ORDER BY model_id, variant, anchor"
            ).fetchall()
    except sqlite3.OperationalError:
        return []
    needle = query.strip().casefold()
    groups: dict[str, list[dict]] = {}
    for row in rows:
        variant = _kie_row(row)
        if interface_type and variant["interface_type"] != interface_type:
            continue
        if provider and variant["provider"] != provider:
            continue
        if unit and variant["canonical_unit"] != unit:
            continue
        price = Decimal(variant["usd_price"])
        if price_min is not None and price < price_min:
            continue
        if price_max is not None and price > price_max:
            continue
        if needle:
            haystack = " ".join(
                (
                    variant["model_name"],
                    variant["model_id"],
                    variant["provider"],
                    variant["interface_type"],
                    variant["variant"],
                    variant["anchor"],
                )
            ).casefold()
            if needle not in haystack:
                continue
        groups.setdefault(variant["model_id"], []).append(variant)
    models = [_kie_group(variants) for variants in groups.values()]
    if sort == "lowest":
        def cheapest(model: dict) -> tuple[bool, Decimal, str]:
            value = model["cheapest_price"]
            return (value is None, Decimal(value) if value else Decimal(0), model["name"].casefold())
        return sorted(models, key=cheapest)
    return sorted(models, key=lambda model: (model["name"].casefold(), model["id"]))


def get_kie_model(database: str, model_id: str) -> dict | None:
    variants = _kie_variants(database, model_id)
    if not variants:
        return None
    model = _kie_group(variants)
    model["variants"] = variants
    return model


def get_kie_filters(database: str) -> dict[str, list[str]]:
    try:
        with _connection(database) as connection:
            rows = connection.execute(
                "SELECT DISTINCT interface_type, provider, canonical_unit FROM kie_prices"
            ).fetchall()
    except sqlite3.OperationalError:
        rows = []
    return {
        "types": sorted({row["interface_type"] for row in rows}, key=str.casefold),
        "providers": sorted({row["provider"] for row in rows if row["provider"]}, key=str.casefold),
        "units": sorted({row["canonical_unit"] for row in rows}, key=str.casefold),
    }


def get_kie_refresh_time(database: str) -> str | None:
    with _connection(database) as connection:
        try:
            row = connection.execute("SELECT refreshed_at FROM kie_state WHERE id = 1").fetchone()
        except sqlite3.OperationalError:
            return None
    return row["refreshed_at"] if row else None


def get_kie_suggestions(database: str, query: str, limit: int = 10) -> list[dict]:
    needle = query.strip().casefold()
    if not needle:
        return []
    try:
        with _connection(database) as connection:
            rows = connection.execute(
                "SELECT DISTINCT model_id, model_name, provider FROM kie_prices "
                "ORDER BY model_name"
            ).fetchall()
    except sqlite3.OperationalError:
        return []
    results = []
    for row in rows:
        haystack = " ".join(
            (row["model_name"], row["model_id"], row["provider"])
        ).casefold()
        if needle not in haystack:
            continue
        results.append(
            {
                "id": row["model_id"],
                "name": row["model_name"],
                "description": row["provider"] or None,
            }
        )
        if len(results) >= limit:
            break
    return results
