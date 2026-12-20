from __future__ import annotations

from price_catalog.kieai import (
    canonical_unit,
    normalize_prices,
    split_description,
    slugify,
)


def record(**overrides):
    base = {
        "modelDescription": "Kling 4.5 preview, text-to-video, 480P",
        "interfaceType": "video",
        "provider": "Kling",
        "creditPrice": "8.8",
        "creditUnit": "per second",
        "usdPrice": "0.044",
        "falPrice": None,
        "discountRate": None,
        "anchor": "https://kie.ai/kling-4-5?model=kling-4.5-preview%2Ftext-to-video",
        "discountPrice": False,
    }
    base.update(overrides)
    return base


def test_split_description_separates_name_and_variant():
    assert split_description("Kling 4.5 preview, text-to-video, 480P") == (
        "Kling 4.5 preview",
        "text-to-video, 480P",
    )


def test_split_description_without_variant_returns_empty_label():
    assert split_description("wan 2.7 image pro") == ("wan 2.7 image pro", "")


def test_canonical_unit_folds_million_tokens_spellings():
    assert canonical_unit("per 1M tokens") == "per million tokens"
    assert canonical_unit("  Per  Million   Tokens ") == "per million tokens"
    assert canonical_unit("per 1,000 characters (min 1,000, rounded up)") == (
        "per 1,000 characters (min 1,000, rounded up)"
    )


def test_slugify_keeps_words_and_numbers():
    assert slugify("Seed3D 3.0") == "seed3d-3-0"
    assert slugify("Ideogram 4.6 Dev") == "ideogram-4-6-dev"


def test_normalize_prices_allows_blank_provider():
    rows = normalize_prices([record(provider="")])

    assert rows[0]["provider"] == ""


def test_normalize_prices_reads_usd_price_and_raw_json():
    rows = normalize_prices([record()])

    assert len(rows) == 1
    row = rows[0]
    assert row["model_id"] == "kling-4-5-preview"
    assert row["model_name"] == "Kling 4.5 preview"
    assert row["variant"] == "text-to-video, 480P"
    assert row["interface_type"] == "video"
    assert row["provider"] == "Kling"
    assert row["usd_price"] == "0.044"
    assert row["credit_price"] == "8.8"
    assert row["canonical_unit"] == "per second"
    assert row["anchor"].startswith("https://kie.ai/")
    assert '"usdPrice":"0.044"' in row["raw_json"]


def test_normalize_prices_rejects_missing_or_non_numeric_price():
    import pytest

    from price_catalog.kieai import KieAiError

    with pytest.raises(KieAiError):
        normalize_prices([record(usdPrice="not-a-number")])
    with pytest.raises(KieAiError):
        normalize_prices([record(usdPrice=None)])
    with pytest.raises(KieAiError):
        normalize_prices([record(modelDescription=None)])


def test_normalize_prices_assigns_deterministic_slug_on_collision():
    rows = normalize_prices(
        [
            record(modelDescription="Foo Bar, a"),
            record(modelDescription="Foo-Bar, b"),
        ]
    )

    assert [row["model_id"] for row in rows] == ["foo-bar", "foo-bar-2"]
    again = normalize_prices(
        [
            record(modelDescription="Foo Bar, a"),
            record(modelDescription="Foo-Bar, b"),
        ]
    )
    assert [row["model_id"] for row in again] == ["foo-bar", "foo-bar-2"]


def test_fetch_prices_walks_all_pages(monkeypatch):
    from price_catalog import kieai

    calls = []

    def fake_post(body):
        calls.append(body["pageNum"])
        if body["pageNum"] == 1:
            return {"code": 200, "data": {"records": [record()], "pages": 2, "total": 2}}
        return {
            "code": 200,
            "data": {
                "records": [record(modelDescription="Kling 4.5 preview, text-to-video, 1080P")],
                "pages": 2,
                "total": 2,
            },
        }

    monkeypatch.setattr(kieai, "_post_json", fake_post)

    rows = kieai.fetch_prices()

    assert calls == [1, 2]
    assert len(rows) == 2


def test_fetch_prices_rejects_error_code_and_empty_records(monkeypatch):
    import pytest

    from price_catalog import kieai
    from price_catalog.kieai import KieAiError

    monkeypatch.setattr(kieai, "_post_json", lambda body: {"code": 500, "msg": "nope"})
    with pytest.raises(KieAiError):
        kieai.fetch_prices()

    monkeypatch.setattr(
        kieai,
        "_post_json",
        lambda body: {"code": 200, "data": {"records": [], "pages": 0, "total": 0}},
    )
    with pytest.raises(KieAiError):
        kieai.fetch_prices()
