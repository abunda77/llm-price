# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Dates are `YYYY-MM-DD`.

## [Unreleased] — 2026-12-20

### Added
- **Kie.ai price page at `/kie`** — a second catalog beside OpenRouter, covering Kie.ai's image, video, music, 3D, audio, and chat models.
  - `price_catalog/kieai.py` fetches Kie.ai's public price endpoint (`POST https://api.kie.ai/client/v1/model-pricing/page`, no API key), walking all pages at 100 rows each and normalizing every record: model name and variant label split from `modelDescription`, unit canonicalization (`per 1M tokens` → `per million tokens`), collision-safe deterministic model slugs, `raw_json` kept. Blank `provider` values are accepted.
  - One table row per model: type(s), provider, lowest price per unit the model has, variant count. The complete variant list (USD, unit, credits, discount, `falPrice`, Kie.ai page link) is shown in the Detail dialog.
  - Filters for search text, type, provider, unit, and USD price range; sort by name or lowest price; 25 rows per page; live suggestions from cache.
  - Side-by-side comparison of exactly two models, including both variant lists.
  - Independent refresh (`POST /kie/refresh`) with its own `Refresh harga Kie.ai` button and timestamp; a failed refresh returns 502 and keeps the previous snapshot. No new environment variables.
  - New SQLite tables `kie_prices` and `kie_state`; storage helpers `replace_kie_prices`, `query_kie_models`, `get_kie_model`, `get_kie_filters`, `get_kie_suggestions`, `get_kie_refresh_time`.
  - New blueprint `price_catalog/kie_routes.py` registered in `create_app`; templates `kie.html`, script `kie.js`, styles for the source switcher and variant table.
- Navigation switch between `OpenRouter` and `Kie.ai` in the top bar of both pages.
- Tests: `tests/test_kieai.py`, `tests/test_kie_storage.py`, `tests/test_kie_views.py` (30 new tests; 73 total).
- Design and plan documents under `docs/superpowers/specs/2026-12-20-kieai-price-page-design.md` and `docs/superpowers/plans/2026-12-20-kieai-price-page.md`.
- `changelog.md` (this file).

### Changed
- `README.md` rewritten to document both pages, the Kie.ai data source, and that Kie.ai needs no API key.
- `price_catalog/types.py` gains `KiePriceRecord`.
- `price_catalog/storage.py` gains `ensure_kie_tables`, which creates the Kie.ai tables at startup.

### Uncommitted OpenRouter work in the working tree (pre-dating the Kie.ai page)
- Model description handling in `price_catalog/openrouter.py`, `routes.py`, `static/catalog.js`, `templates/catalog.html`, and `tests/test_model_description.py`.

## [0.4.0] — 2026-12-18

### Added
- Model detail view and side-by-side comparison of exactly two models (`f132909`).
- Searchable, filterable, paginated model price table (`897ddfc`).
- OpenRouter catalog fetch and SQLite caching (`e42fd9d`).
- SQLite catalog storage and session login (`d379d27`).
- Flask app skeleton and environment configuration (`ac11563`).
- Local setup documentation for the OpenRouter catalog (`2aee821`).

### Fixed
- Price filters now use displayed units (USD per 1M tokens) instead of raw per-token values (`9f00542`).
- `.env` installation error (`d27cfa4`); credentials fix (`95b6806`); styling update (`a67694b`).

## [0.1.0] — 2026-12-18

### Added
- Initial project: PRD and repository scaffold (`16849a0`), worktree ignore file (`81b58e8`).
