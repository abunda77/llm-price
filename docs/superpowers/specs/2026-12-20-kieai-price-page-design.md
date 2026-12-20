# Kie.ai Model Price Page — Design

## Intent

Add a Kie.ai price catalog as a **separate page** beside the existing OpenRouter catalog. Kie.ai's pricing covers models OpenRouter does not: video, image, music, 3D, and chat. The two pages share login and navigation, but never mix data, storage, filters, or refresh state, so the OpenRouter page and its refresh timestamp stay untouched.

## Approaches considered

1. **Provider tab inside the OpenRouter table.** Rejected: the two sources price differently (OpenRouter stores USD per token for one chat model; Kie.ai prices per second, per image, per request, per model, or per token) and model ids do not match across providers.
2. **Merged catalog labeled by provider.** Rejected: forces Kie.ai's mixed units into OpenRouter's input/output token columns and duplicates rows for the same model.
3. **Separate `/kie` page (chosen).** OpenRouter's module, tables, template, and refresh behavior stay as they are. The Kie.ai page has its own table, filters, storage, refresh button, and timestamp. A server-rendered navigation switch (`OpenRouter | Kie.ai`) appears in both top bars.
4. **Row per price variant (considered and rejected).** 701 rows, most of them resolution/duration variants of the same model, is noisy to scan; the user chose one row per model with variants in the detail dialog.

## Goals

- Browse Kie.ai models on `/kie`, one table row per **model**, with its full variant price list in the Detail dialog.
- Represent Kie.ai's real pricing shape: a model can have several variants, and its variants can use more than one unit (`per second`, `per image`, `per million tokens`, `per request`, `per model`, …) and, in one case, more than one type.
- Filter by search text, type (`image`, `video`, `music`, `chat`, `3D`, `audio`), provider, unit, and price range in USD; sort by name or lowest price; paginate like the OpenRouter page.
- Refresh from Kie.ai only on explicit **Refresh harga Kie.ai** (plus first load when the Kie.ai cache is empty). Its `last refreshed` timestamp is independent of OpenRouter's.
- Detail dialog shows every cached field of every variant: variant label, USD price, unit, credit price, discount rate, `falPrice`, and a link to the model's Kie.ai page.
- Compare exactly two models side by side, including their variant price lists.
- Live suggestions from cache while typing; no network call per keystroke.

## Non-goals / anti-goals

- No cross-provider comparison and no shared model id between providers.
- No change to OpenRouter fetching, storage, filtering, or templates beyond adding the nav switch.
- No new environment variables: the Kie.ai price endpoint is public.
- No background polling; no per-row detail fetch from Kie.ai (its price endpoint is list-only, so every detail view is served from cache).
- No currency conversion, no budget estimation, no image/video generation.

## Constraints found in research

- Kie.ai's prices are served by its own site endpoint, not by a documented API in `docs.kie.ai` (the docs only link to the pricing page). Its response shape is not contractually stable.
  - `POST https://api.kie.ai/client/v1/model-pricing/page` with JSON body `{pageNum, pageSize (max 100), interfaceType, modelDescription}` returns `{code, data: {records, total, pages}}`.
  - `GET https://api.kie.ai/client/v1/model-pricing/count` returns per-type counts.
  - Both answer without authentication.
- Snapshot on 2026-12-20: 701 price rows, 8 pages of 100, 154 distinct models. Row fields: `anchor` (model page URL, sometimes with `?model=…`), `modelDescription` (`"<model name>, <variant…>"`), `interfaceType`, `provider`, `creditPrice`, `creditUnit`, `usdPrice`, `falPrice`, `discountRate`, `discountPrice`.
- Every row has a numeric `usdPrice` (`usdPrice = creditPrice / 200` throughout; a credit is $0.005). `creditUnit` is one of 14 spellings: `per second` (231), `per image` (178), `per million tokens` (134), `per video` (90), `per request` (32), `per model` (17), `per 1M tokens` (4), `per 1000 characters` (3), `per upscale` (3), `per minute` (2), `per generation` (2), `per 1,000 characters (min 1,000, rounded up)` (2), `per megapixel` (2), `per 2 images` (1).
- `interfaceType` values: `3D`, `audio`, `chat`, `image`, `music`, `video`. One model (`grok-imagine`) spans two types.
- Model grouping: the first comma segment of `modelDescription`, casefolded, yields 154 models with **no slug collisions**. The variant label is the remaining comma segments joined (empty for 3 single-variant models).
- 51 models appear under more than one `anchor` (different anchors per capability, e.g. text-to-video vs image-to-video). Anchor is therefore a per-variant link, not a model identity.
- 6 models have variants in more than one unit (e.g. `qwen image`: `per megapixel` and `per image`; `minimax h3`: `per second` and `per image`). A single "starting at" price without its unit would mislead, so the table shows the lowest price **per unit** the model has.
- Variant labels are unique within each model in this snapshot.
- The response was identical across repeated calls during research.

## Design

- **Page:** `GET /kie`, login required, renders `kie.html`. The top bar of both pages shows `OpenRouter` and `Kie.ai` links.
- **Table, one row per model.** Columns: Model (name + slug), Tipe (types joined, e.g. `image, video`), Provider, Harga terendah (one line per unit the model has: `$0.044 / per second`), Jumlah varian, Detail, and a Compare checkbox. No playground column (non-chat models have no chat playground).
- **Model identity:** `id` = slug of the casefolded model name (`negatif`→ stable, e.g. `kling-4-5-preview`); display name = the original first segment. On slug collision, later names get a `-2`, `-3` suffix in ascending name order so ids are deterministic.
- **Steps of a query:** load cached rows → drop rows whose type does not match the type filter and whose canonical unit does not match the unit filter → group rows by model id → drop models whose **lowest** `usdPrice` among the surviving rows is outside the price range → match search text against model name, slug, provider, and any surviving row's variant text → sort (name, or lowest price) → paginate. Grouping in Python over at most ~700 rows; no denormalized summary table that can go stale.
- **Canonical unit:** `creditUnit` trimmed, lowercased, and `per 1m tokens` folded to `per million tokens`. The two character-billing spellings stay distinct because one is a rounded-up minimum; the raw string is kept in `raw_json`.
- **Storage:** two new tables created by `init_db`, alongside the OpenRouter tables:
  - `kie_prices (model_id, model_name, variant, interface_type, provider, usd_price, credit_price, credit_unit, canonical_unit, discount_rate, fal_price, anchor, raw_json)`.
  - `kie_state (id PRIMARY KEY CHECK (id = 1), refreshed_at)`.
  - `replace_kie_catalog` replaces all rows and the timestamp in one transaction, mirroring `replace_catalog`. A failed fetch leaves the previous rows and timestamp untouched.
- **Fetching:** new module `price_catalog/kieai.py` with `fetch_prices() -> list[KiePriceRecord]` that walks `pageNum` from 1 until `pages`, uses `pageSize` 100, maps each record to a typed row, and raises `KieAiError` on HTTP/network/JSON failure, a non-200 `code`, or an empty result. Timeout and error style mirror `openrouter.py`.
- **Routes:** new `price_catalog/kie_routes.py`, own Blueprint, reusing `login_required`:
  - `GET /kie` page, `POST /kie/refresh` (refresh then redirect; error shown on the page with 502 like OpenRouter's refresh),
  - `GET /kie/api/models` (filtered/sorted/paginated JSON list), `GET /kie/api/models/<model_id>` (model + its variant rows from cache, 404 if unknown), `GET /kie/api/compare?model_id=A&model_id=B` (exactly two different cached models, else 400), `GET /kie/api/suggest?q=` (up to 10 cached models).
- **Detail dialog:** model name, provider, types, and a variant table: Variant, USD / unit, Kredit, Diskon, `falPrice`, link to the Kie.ai page (`anchor`).
- **Compare dialog:** two models' variant tables side by side.
- **Client script:** `static/kie.js` — the subset of `catalog.js` that applies (debounced suggestions, fetch-driven filtering, pagination, detail and compare dialogs). Search box has no free-text price formatting of per-token values; prices show the row's own unit.

## Verification

- `kieai.normalize` / `fetch_prices` tests over recorded payloads: multi-page fetch, `code != 200`, malformed record, empty records, unit canonicalization, variant label extraction, slug and collision handling.
- Storage tests: replace, timestamp isolation from OpenRouter, group query filters (type, unit, provider, price range, search), sorting, pagination.
- Route tests: login gate, page render, JSON list, detail, compare validation, suggest, refresh success, and refresh failure leaving cached rows intact.
- Full pytest run, plus one manual load of `/kie` against the live endpoint.
