from __future__ import annotations

from decimal import Decimal

from price_catalog.storage import (
    get_kie_model,
    get_kie_refresh_time,
    get_refresh_time,
    init_db,
    query_kie_models,
    replace_catalog,
    replace_kie_prices,
)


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


def seed(database, rows, refreshed_at="2026-01-01T00:00:00Z"):
    init_db(database)
    replace_kie_prices(database, rows, refreshed_at)


def test_replace_kie_prices_stores_rows_and_timestamp(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(database, [price(), price(variant="text-to-video, 1080P", usd_price="0.177")])

    rows = query_kie_models(database)

    assert [row["id"] for row in rows] == ["kling-4-5-preview"]
    assert rows[0]["variant_count"] == 2
    assert get_kie_refresh_time(database) == "2026-01-01T00:00:00Z"


def test_replace_kie_prices_is_atomic_and_leaves_previous_rows_on_failure(tmp_path):
    import pytest

    database = str(tmp_path / "models.sqlite3")
    seed(database, [price()])

    with pytest.raises(TypeError):
        replace_kie_prices(database, [{"model_id": "x"}], "2026-02-01T00:00:00Z")

    rows = query_kie_models(database)
    assert [row["id"] for row in rows] == ["kling-4-5-preview"]
    assert get_kie_refresh_time(database) == "2026-01-01T00:00:00Z"


def test_kie_refresh_time_is_independent_from_openrouter_state(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    init_db(database)
    replace_catalog(database, [], "2025-01-01T00:00:00Z")
    replace_kie_prices(database, [price()], "2026-01-01T00:00:00Z")

    assert get_refresh_time(database) == "2025-01-01T00:00:00Z"
    assert get_kie_refresh_time(database) == "2026-01-01T00:00:00Z"

    replace_catalog(database, [], "2025-06-01T00:00:00Z")
    assert get_kie_refresh_time(database) == "2026-01-01T00:00:00Z"


def test_lowest_price_is_reported_per_unit(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(
        database,
        [
            price(
                model_id="minimax-h3",
                model_name="MiniMax H3",
                provider="MiniMax",
                variant="text to video, 2K",
                usd_price="0.065",
                canonical_unit="per second",
            ),
            price(
                model_id="minimax-h3",
                model_name="MiniMax H3",
                provider="MiniMax",
                variant="image input, 2k",
                usd_price="0.02",
                canonical_unit="per image",
            ),
            price(
                model_id="minimax-h3",
                model_name="MiniMax H3",
                provider="MiniMax",
                variant="text to video, 768p",
                usd_price="0.04",
                canonical_unit="per second",
            ),
        ],
    )

    [model] = query_kie_models(database)

    assert model["lowest"] == [
        {"usd_price": "0.02", "unit": "per image"},
        {"usd_price": "0.04", "unit": "per second"},
    ]
    assert model["cheapest_price"] == "0.02"
    assert model["units"] == ["per image", "per second"]


def test_filters_narrow_variants_before_lowest_price(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(
        database,
        [
            price(provider="Kling"),
            price(
                model_id="seedream-5-5",
                model_name="Seedream 5.5",
                provider="ByteDance",
                variant="text to image, 2K",
                interface_type="image",
                usd_price="0.03",
                canonical_unit="per image",
                credit_unit="per image",
                anchor="https://kie.ai/seedream-5-5",
            ),
        ],
    )

    assert [row["id"] for row in query_kie_models(database, interface_type="image")] == [
        "seedream-5-5"
    ]
    assert [row["id"] for row in query_kie_models(database, provider="Kling")] == [
        "kling-4-5-preview"
    ]
    assert [row["id"] for row in query_kie_models(database, unit="per image")] == ["seedream-5-5"]
    assert query_kie_models(database, interface_type="chat") == []


def test_price_range_uses_cheapest_surviving_variant(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(
        database,
        [
            price(model_id="kling-4-5-preview", model_name="Kling 4.5 preview"),
            price(
                model_id="claude-opus-4-8",
                model_name="Claude-Opus-4-8",
                variant="Input",
                interface_type="chat",
                provider="Anthropic",
                usd_price="2",
                canonical_unit="per million tokens",
                credit_unit="per million tokens",
                anchor="https://kie.ai/claude-opus-4-8",
            ),
        ],
    )

    cheap = query_kie_models(database, price_max=Decimal("0.05"))
    assert [row["id"] for row in cheap] == ["kling-4-5-preview"]

    wide = query_kie_models(database, price_min=Decimal("0.05"), price_max=Decimal("3"))
    assert [row["id"] for row in wide] == ["claude-opus-4-8"]


def test_search_matches_name_provider_and_variant(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(database, [price(variant="text-to-video, 480P", provider="Kling")])

    assert [row["id"] for row in query_kie_models(database, query="kling")]
    assert [row["id"] for row in query_kie_models(database, query="480p")]
    assert query_kie_models(database, query="anthropic") == []


def test_sort_by_lowest_price(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(
        database,
        [
            price(model_id="expensive", model_name="Expensive", usd_price="1.5"),
            price(model_id="cheap", model_name="Cheap", usd_price="0.01"),
        ],
    )

    assert [row["id"] for row in query_kie_models(database, sort="lowest")] == [
        "cheap",
        "expensive",
    ]
    assert [row["id"] for row in query_kie_models(database, sort="name")] == [
        "cheap",
            "expensive",
    ]


def test_get_kie_model_returns_all_variants(tmp_path):
    database = str(tmp_path / "models.sqlite3")
    seed(
        database,
        [
            price(variant="text-to-video, 480P", usd_price="0.044"),
            price(variant="text-to-video, 1080P", usd_price="0.177"),
        ],
    )

    model = get_kie_model(database, "kling-4-5-preview")

    assert model["name"] == "Kling 4.5 preview"
    prices = {variant["variant"]: variant["usd_price"] for variant in model["variants"]}
    assert prices == {"text-to-video, 480P": "0.044", "text-to-video, 1080P": "0.177"}
    assert get_kie_model(database, "missing") is None
