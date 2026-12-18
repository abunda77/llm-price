from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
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
