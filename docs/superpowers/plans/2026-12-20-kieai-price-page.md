# Kie.ai Price Page — Implementation Plan

Spec: `docs/superpowers/specs/2026-12-20-kieai-price-page-design.md`

## File structure

| File | Change |
|---|---|
| `price_catalog/types.py` | add `KiePriceRecord`, `KieCacheRow` TypedDicts |
| `price_catalog/kieai.py` | new: fetch + normalize Kie.ai price rows |
| `price_catalog/storage.py` | new tables in `init_db`, replace/read/query Kie.ai rows |
| `price_catalog/kie_routes.py` | new blueprint: `/kie` page + JSON API + refresh |
| `price_catalog/__init__.py` | register `kie` blueprint |
| `price_catalog/templates/kie.html` | new page |
| `price_catalog/templates/catalog.html` | add nav switch to top bar |
| `price_catalog/static/kie.js` | new client script |
| `price_catalog/static/style.css` | nav switch + variant table styles |
| `tests/test_kieai.py` | fetch/normalize unit tests |
| `tests/test_kie_storage.py` | storage + grouping/query tests |
| `tests/test_kie_views.py` | route tests |

## Task 1 — Kie.ai fetch & normalize (`price_catalog/kieai.py`)

Interfaces:
- `class KieAiError(RuntimeError)`
- `canonical_unit(unit: str) -> str` — trim, lowercase, fold `per 1m tokens` → `per million tokens`.
- `split_description(description: str) -> tuple[str, str]` — first comma segment = model name, rest joined `", "` = variant label (may be `""`).
- `slugify(name: str) -> str` — lowercase, non-alnum runs → `-`, trimmed.
- `normalize_prices(records: Sequence[object]) -> list[KiePriceRecord]` — validates each record (`modelDescription`, `interfaceType`, `provider`, `usdPrice`, `creditPrice`, `creditUnit`, `anchor` are strings; `usdPrice` parses as `Decimal`), assigns `model_id` = slug with deterministic `-2`, `-3` suffix on collision in ascending casefolded-name order, preserves `raw_json`.
- `fetch_prices(page_size: int = 100) -> list[KiePriceRecord]` — POST `https://api.kie.ai/client/v1/model-pricing/page` pageNum 1.. until `pages`, raise `KieAiError` on HTTP/network/JSON failure, `code != 200`, malformed payload, or empty result.

Tests (`tests/test_kieai.py`):
1. `test_split_description_separates_name_and_variant`
2. `test_split_description_without_variant_returns_empty_label`
3. `test_canonical_unit_folds_million_tokens_spellings`
4. `test_normalize_prices_reads_usd_price_and_raw_json`
5. `test_normalize_prices_rejects_missing_or_non_numeric_price`
6. `test_normalize_prices_assigns_deterministic_slug_on_collision`
7. `test_fetch_prices_walks_all_pages`
8. `test_fetch_prices_rejects_error_code_and_empty_records`

Run: `.venv/Scripts/python.exe -m pytest tests/test_kieai.py -q`

## Task 2 — Storage (`price_catalog/storage.py`)

Tables added in `init_db`:
```sql
CREATE TABLE IF NOT EXISTS kie_prices (
    model_id TEXT NOT NULL, model_name TEXT NOT NULL, variant TEXT NOT NULL,
    interface_type TEXT NOT NULL, provider TEXT NOT NULL,
    usd_price TEXT NOT NULL, credit_price TEXT NOT NULL,
    credit_unit TEXT NOT NULL, canonical_unit TEXT NOT NULL,
    discount_rate TEXT, fal_price TEXT, anchor TEXT NOT NULL, raw_json TEXT NOT NULL,
    PRIMARY KEY (model_id, variant, anchor)
);
CREATE TABLE IF NOT EXISTS kie_state (
    id INTEGER PRIMARY KEY CHECK (id = 1), refreshed_at TEXT
);
```

Interfaces:
- `replace_kie_prices(database: str, prices: Sequence[KiePriceRecord], refreshed_at: str) -> None` — one transaction, delete-then-insert, upsert `kie_state`.
- `get_kie_refresh_time(database: str) -> str | None`
- `query_kie_models(database: str, *, query: str = "", interface_type: str = "", provider: str = "", unit: str = "", price_min: Decimal | None = None, price_max: Decimal | None = None, sort: str = "name") -> list[dict]` — rows → drop rows failing type/unit filter → group by `model_id` → drop models whose cheapest surviving row is outside price range → search over name, model_id, provider, variant text → sort `name` or `lowest`.
- `get_kie_model(database: str, model_id: str) -> dict | None` — model with **all** variants from cache.

Grouped model shape:
```python
{"id", "name", "provider", "types": list[str], "units": list[str],
 "lowest": [{"usd_price": str, "unit": str}],   # cheapest surviving row per canonical unit
 "cheapest_price": str, "variant_count": int, "variants": [...]}  # variants only in detail
```

Tests (`tests/test_kie_storage.py`): replace+read, refresh-time isolation from OpenRouter state, type/unit/provider/price filters, search, sort, group lowest-per-unit, variant count, detail returns all variants, missing model returns None.

Run: `.venv/Scripts/python.exe -m pytest tests/test_kie_storage.py -q`

## Task 3 — Routes + blueprint (`price_catalog/kie_routes.py`, `__init__.py`)

Interfaces:
- `kie_bp = Blueprint("kie", __name__)`
- `GET /kie` — login required; initial refresh when `kie_state` empty; renders `kie.html`.
- `POST /kie/refresh` — refresh then redirect, `502` body on failure leaving cache intact.
- `GET /kie/api/models` — same envelope as `/api/models` (`models`, `page`, `pages`, `total`, `per_page`, `refreshed_at`).
- `GET /kie/api/models/<model_id>` — model + all variants from cache, `404` when unknown.
- `GET /kie/api/compare?model_id=A&model_id=B` — exactly two distinct cached models else `400`.
- `GET /kie/api/suggest?q=` — up to 10 cached models `{id, name, description}`.
- `PER_PAGE = 25`, `_price_filter` in USD (no million scaling — Kie.ai prices are already USD per unit).

Tests (`tests/test_kie_views.py`): login gate, page renders name + unit, initial fetch once, refresh success/failure, list filtering JSON, detail 404/200, compare validation, suggest cache-only.

Run: `.venv/Scripts/python.exe -m pytest tests/test_kie_views.py -q`

## Task 4 — Template, CSS, JS, nav switch

- `catalog.html`: add `<nav class="topbar__nav">` with `OpenRouter` (current) and `Kie.ai`.
- `kie.html`: mirror `catalog.html` structure; title `Harga Model Kie.ai`, columns Model, Tipe, Provider, Harga terendah, Varian, Bandingkan, Detail; filters: search, type select, provider select, unit select, price min/max, sort; refreshed timestamp; refresh button; dialogs.
- `static/kie.js`: mirror `catalog.js` with Kie columns and variant-table detail/compare rendering.
- `static/style.css`: add `.topbar__nav` and `.variant-table` styles.

Run full suite: `.venv/Scripts/python.exe -m pytest -q`, then manual smoke against live endpoint.

## Verification

`.venv/Scripts/python.exe -m pytest -q` green; one live fetch through `fetch_prices()` and one `/kie` load through the app test client.
