# OpenRouter Model Price Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a localhost-first Python app that authenticates with environment credentials and displays cached OpenRouter model prices with search suggestions, model details, and two-model comparison.

**Architecture:** Flask serves a server-rendered catalog and local JSON endpoints. SQLite stores the latest normalized model snapshot; OpenRouter calls stay server-side and are limited to initial population, explicit Refresh, and a one-time cached detail fallback when a model record lacks requested details. Small plain JavaScript handles autocomplete, dialogs, filters, and comparison selection.

**Tech Stack:** Python 3.11+, Flask, SQLite (stdlib), pytest, browser-native JavaScript/CSS.

**Spec:** `docs/superpowers/specs/2025-03-01-openrouter-price-catalog-design.md`

## Global Constraints

- The API call and database writes stay server-side. The app is intended for private/local use, not hardened public multi-tenant deployment.
- Initial deployment runs on localhost. Keep the app deployable to a VPS later, but VPS setup is out of scope for the first implementation; do not expose Flask's development server directly to the internet. A VPS deployment should use HTTPS through a production server/reverse proxy and secure session-cookie settings.
- Python web framework: Flask; storage: SQLite. Reuse the project's existing conventions if any are added before implementation.
- Environment configuration: OpenRouter API key, app username, app password, and session secret. No secret values go in source control.
- The API call and database writes stay server-side. Keep the UI responsive on smaller screens; do not introduce a frontend framework unless implementation proves the plain template/JavaScript approach insufficient.
- Search and suggestions use cached records only; no automatic polling or OpenRouter call per keystroke.

## Review Focus

- **Missing secrets/configuration:** startup must fail with an actionable message rather than run with default credentials. Pin with `test_missing_required_environment_values_fail_closed` in Task 1.
- **Unauthenticated access and session behavior:** protected routes redirect to login, incorrect credentials fail, valid login succeeds, and logout clears access. Pin with auth route tests in Task 2.
- **OpenRouter errors, malformed JSON, or partial records:** a failed refresh must leave the previous snapshot and timestamp unchanged. Pin with `test_refresh_failure_preserves_snapshot` and `test_refresh_rejects_malformed_catalog` in Task 3.
- **Legacy/current model field variation and absent metadata/prices:** models lacking optional fields still render, modalities normalize to readable labels, and unknown price remains unavailable (not zero). Pin with `test_normalize_legacy_and_current_model_shapes` in Task 3 and rendering tests in Task 5.
- **Invalid or incomplete comparison selection:** comparing requires exactly two distinct cached model IDs; zero, one, repeated, or missing IDs return a safe validation response. Pin with `test_compare_requires_two_distinct_cached_models` in Task 5.

---

## File Structure

- `app.py` — Flask app factory entry point and localhost development runner.
- `price_catalog/config.py` — required environment settings and test overrides.
- `price_catalog/types.py` — shared normalized `ModelRecord` type.
- `price_catalog/storage.py` — SQLite schema, model snapshot transactions, search, and reads.
- `price_catalog/openrouter.py` — HTTP access and normalization of OpenRouter model records.
- `price_catalog/routes.py` — login/logout, catalog, refresh, suggestions, detail, and comparison routes.
- `price_catalog/templates/login.html` — login form.
- `price_catalog/templates/catalog.html` — catalog table, filters, details/comparison dialog shells.
- `price_catalog/static/catalog.js` — local autocomplete, table controls, and dialog/comparison UI.
- `price_catalog/static/style.css` — responsive styling.
- `tests/conftest.py` and `tests/test_*.py` — isolated app/SQLite fixtures and behavior tests.
- `requirements.txt`, `.env.example`, `.gitignore`, `README.md` — install, environment, secret exclusion, run, and usage instructions.

**Repository note:** The project folder currently has no Git repository. Initialize it with `git init` before the first task commit; do not create any remote or push.

## Task 1: Create app skeleton and fail-closed configuration

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `price_catalog/__init__.py`
- Create: `price_catalog/config.py`
- Create: `price_catalog/types.py`
- Create: `app.py`
- Test: `tests/conftest.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `ModelRecord`, a TypedDict with `id: str`, `name: str`, `description: str | None`, `context_length: int | None`, `prompt_price: str | None`, `completion_price: str | None`, `input_modalities: list[str]`, `output_modalities: list[str]`, and `raw_json: str`.
- Produces: `load_config(environ: Mapping[str, str]) -> dict[str, object]` requiring `OPENROUTER_API_KEY`, `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET`; `create_app(test_config: dict[str, object] | None = None) -> Flask`.
- Default database path is `instance/models.sqlite3`; test config can override `DATABASE` and inject secrets.

- [ ] **Step 1: Write failing configuration/app factory tests**

Add `test_missing_required_environment_values_fail_closed`, `test_load_config_maps_required_values`, and `test_create_app_uses_test_config`.

- [ ] **Step 2: Run tests and verify they fail**

Run: `python -m pytest tests/test_config.py -q`
Expected: FAIL because the configuration module and app factory do not exist.

- [ ] **Step 3: Implement configuration and app factory**

Create settings from the supplied environment mapping; report all missing required variable names without printing secret values. `create_app` loads config and sets Flask's secret key. Task 2 adds and registers the catalog blueprint. Set session-cookie defaults with `HttpOnly` and `SameSite=Lax`; allow HTTPS deployments to enable `Secure` through config.

- [ ] **Step 4: Verify configuration tests pass**

Run: `python -m pytest tests/test_config.py -q`
Expected: PASS, including fail-closed behavior.

- [ ] **Step 5: Commit the app skeleton**

```bash
git add requirements.txt .gitignore .env.example price_catalog/__init__.py price_catalog/config.py price_catalog/types.py app.py tests/conftest.py tests/test_config.py
git commit -m "create Flask app skeleton and environment config"
```

## Task 2: Add SQLite model storage and authenticated routes

**Files:**
- Create: `price_catalog/storage.py`
- Create: `price_catalog/routes.py`
- Create: `price_catalog/templates/login.html`
- Modify: `price_catalog/__init__.py` (register routes and initialize SQLite at app startup)
- Test: `tests/test_auth.py`
- Test: `tests/test_storage.py`

**Interfaces:**
- Consumes: Task 1's `create_app`, `ModelRecord`, and `DATABASE` config.
- Produces: `init_db(database: str) -> None`, `replace_catalog(database: str, models: Sequence[ModelRecord], refreshed_at: str) -> None`, `cache_model(database: str, model: ModelRecord) -> None`, `get_model(database: str, model_id: str) -> ModelRecord | None`, `get_refresh_time(database: str) -> str | None`, and `query_models(database: str, query: str = "", input_min: Decimal | None = None, input_max: Decimal | None = None, output_min: Decimal | None = None, output_max: Decimal | None = None) -> list[ModelRecord]`.
- Produces routes: `GET/POST /login`, `POST /logout`, and protected `GET /`.

- [ ] **Step 1: Write failing SQLite and authentication tests**

Add `test_replace_catalog_is_atomic`, `test_cache_model_does_not_change_catalog_refresh_time`, `test_query_models_applies_keyword_and_price_filters`, `test_unauthenticated_catalog_redirects`, `test_login_rejects_wrong_credentials`, `test_login_allows_valid_credentials`, and `test_logout_clears_session`. Use a temporary SQLite file per test.

- [ ] **Step 2: Run tests and verify they fail**

Run: `python -m pytest tests/test_storage.py tests/test_auth.py -q`
Expected: FAIL because storage and routes have not been implemented.

- [ ] **Step 3: Implement SQLite schema and storage functions**

Store model ID, name, description, context length, raw input/output price strings, normalized modality JSON, raw model JSON, and catalog refresh timestamp. Replace the full catalog transactionally; `cache_model` upserts a single detail fallback without changing the full-catalog refresh timestamp. Preserve previous data if writes fail. Use Decimal comparisons for filters and treat missing prices as unavailable, never as zero.

- [ ] **Step 4: Implement login and session-protected catalog route**

Compare submitted credentials against app configuration using constant-time comparisons. Protect the catalog and future API routes; logout clears the session. Do not include secrets in error messages or templates.

- [ ] **Step 5: Run tests and verify they pass**

Run: `python -m pytest tests/test_storage.py tests/test_auth.py -q`
Expected: PASS for transaction rollback, filters, redirects, valid/invalid credentials, and logout.

- [ ] **Step 6: Commit storage and authentication**

```bash
git add price_catalog/storage.py price_catalog/routes.py price_catalog/templates/login.html tests/test_auth.py tests/test_storage.py
git commit -m "add SQLite catalog storage and login"
```

## Task 3: Integrate OpenRouter catalog and refresh

**Files:**
- Create: `price_catalog/openrouter.py`
- Modify: `price_catalog/routes.py`
- Modify: `price_catalog/storage.py`
- Test: `tests/test_openrouter.py`
- Test: `tests/test_refresh.py`

**Interfaces:**
- Consumes: Task 2's `replace_catalog`, `get_model`, `get_refresh_time`, and session protection.
- Produces: `normalize_model(record: Mapping[str, object]) -> ModelRecord`, `fetch_models(api_key: str) -> list[ModelRecord]`, and `fetch_model(api_key: str, model_id: str) -> ModelRecord` using `https://openrouter.ai/api/v1`.
- Produces protected `POST /refresh`; records use OpenRouter's `id`, `name`, `description`, context length, pricing, and input/output modalities when present.

- [ ] **Step 1: Write failing normalization and HTTP client tests**

Add `test_normalize_legacy_and_current_model_shapes`, `test_missing_price_is_none_not_zero`, `test_fetch_models_uses_server_api_key`, and `test_fetch_model_encodes_author_and_slug`. Mock HTTP responses; never make live API calls in tests.

- [ ] **Step 2: Run tests and verify they fail**

Run: `python -m pytest tests/test_openrouter.py -q`
Expected: FAIL because the OpenRouter client does not exist.

- [ ] **Step 3: Implement model normalization and OpenRouter requests**

Use `GET /models` for catalog refresh and `GET /model/{author}/{slug}` for the optional detail fallback. Parse the model ID into author/slug safely, URL-encode path components, send the configured API key only in the server-side Authorization header, apply a finite timeout, and reject non-2xx or invalid JSON responses. Normalize both legacy object modalities/pricing and current array-shaped modalities/pricing while retaining raw records. Keep monetary values as decimal strings/Decimal.

- [ ] **Step 4: Verify client/normalization tests pass**

Run: `python -m pytest tests/test_openrouter.py -q`
Expected: PASS for both shapes, missing data, and mocked request details.

- [ ] **Step 5: Write failing refresh route tests**

Add `test_first_empty_cache_fetches_once`, `test_refresh_updates_models_and_timestamp`, `test_refresh_failure_preserves_snapshot`, and `test_refresh_rejects_malformed_catalog`. Mock `fetch_models`; assert subsequent catalog reads do not call OpenRouter again.

- [ ] **Step 6: Run refresh tests and verify they fail**

Run: `python -m pytest tests/test_refresh.py -q`
Expected: FAIL because refresh behavior is not implemented.

- [ ] **Step 7: Implement first-load and explicit refresh behavior**

On empty database, fetch once to populate; after that, only `POST /refresh` fetches the full catalog. Validate the full response before committing it. If request/parse/storage fails, show an error and retain the previous snapshot and timestamp. Display the last refresh time.

- [ ] **Step 8: Run refresh tests and verify they pass**

Run: `python -m pytest tests/test_openrouter.py tests/test_refresh.py -q`
Expected: PASS; failure cases leave the prior snapshot intact.

- [ ] **Step 9: Commit OpenRouter integration**

```bash
git add price_catalog/openrouter.py price_catalog/routes.py price_catalog/storage.py tests/test_openrouter.py tests/test_refresh.py
git commit -m "fetch and cache OpenRouter model catalog"
```

## Task 4: Build catalog table, filters, and cached autocomplete

**Files:**
- Create: `price_catalog/templates/catalog.html`
- Create: `price_catalog/static/catalog.js`
- Create: `price_catalog/static/style.css`
- Modify: `price_catalog/routes.py`
- Modify: `price_catalog/storage.py`
- Test: `tests/test_catalog_views.py`

**Interfaces:**
- Consumes: Task 2 `query_models` and `get_refresh_time`; Task 3 normalized records.
- Produces: `GET /api/suggest?q=<text>` returning at most 10 cached `{id, name, description}` matches, plus `GET /api/models` returning the currently filtered model rows.

- [ ] **Step 1: Write failing route tests**

Add `test_catalog_renders_prices_and_units`, `test_suggestions_use_cached_records_only`, `test_suggestions_are_limited_to_ten`, `test_suggestions_return_no_results_for_empty_query`, and `test_price_filters_are_independent`. Assert suggestions make zero OpenRouter calls and prices have clear USD-per-million-token labels.

- [ ] **Step 2: Run tests and verify they fail**

Run: `python -m pytest tests/test_catalog_views.py -q`
Expected: FAIL because catalog template and API routes do not exist.

- [ ] **Step 3: Implement protected catalog and suggestion routes**

Use database filters and return only the fields needed by the browser. The suggestion route performs case-insensitive matching over model ID/name/description against SQLite only. Reject or normalize invalid numeric filter inputs without a 500 response.

- [ ] **Step 4: Implement responsive table and autocomplete behavior**

Render model name/ID, input/output prices, description/context where available, separate min/max price filters, sort controls, last refresh time, and Refresh button. Debounce the local suggestion request; support mouse selection and ArrowUp/ArrowDown/Enter/Escape. Selecting a suggestion narrows the displayed models while retaining filter state. Escape closes the list; empty/no-match states are visible.

- [ ] **Step 5: Run catalog route tests**

Run: `python -m pytest tests/test_catalog_views.py -q`
Expected: PASS; suggestions are served exclusively from SQLite and filter values do not cross-apply.

- [ ] **Step 6: Commit the searchable catalog UI**

```bash
git add price_catalog/templates/catalog.html price_catalog/static/catalog.js price_catalog/static/style.css price_catalog/routes.py price_catalog/storage.py tests/test_catalog_views.py
git commit -m "add searchable model price table"
```

## Task 5: Add model detail and two-model comparison

**Files:**
- Modify: `price_catalog/routes.py`
- Modify: `price_catalog/templates/catalog.html`
- Modify: `price_catalog/static/catalog.js`
- Modify: `price_catalog/static/style.css`
- Test: `tests/test_model_views.py`

**Interfaces:**
- Consumes: Task 2 `get_model` and `cache_model`; Task 3 `fetch_model`; Task 4 cached table/search state.
- Produces: protected `GET /api/models/<path:model_id>` for cached detail, with server-side single-model endpoint fallback only if the cached record is absent; successful fallback data is normalized and cached. Missing optional fields on an existing record display as unavailable and do not trigger a request. Produces `GET /api/compare?model_id=<id>&model_id=<id>` requiring exactly two distinct IDs and returning side-by-side comparison data.

- [ ] **Step 1: Write failing detail/comparison tests**

Add `test_detail_shows_modalities_and_metadata`, `test_detail_fallback_is_cached_for_next_view`, `test_untrusted_model_description_is_escaped`, `test_compare_returns_two_distinct_cached_models`, and `test_compare_requires_two_distinct_cached_models`. Verify legacy string modalities and current typed modality objects render as readable labels. Test 0, 1, duplicate, unknown, and 3 submitted IDs.

- [ ] **Step 2: Run tests and verify they fail**

Run: `python -m pytest tests/test_model_views.py -q`
Expected: FAIL because detail and comparison routes do not exist.

- [ ] **Step 3: Implement cached detail and comparison routes**

Read detail from SQLite first. If the record is absent, call the single-model endpoint server-side once, normalize it, and use `cache_model` so future views use SQLite without changing the full-catalog refresh timestamp. Missing optional metadata on an existing record is shown as unavailable; it does not trigger an API call. Comparison must accept exactly two distinct cached model IDs and return prices, input/output modalities, context length, and description where available; invalid selections return a 400 response without fetching the API.

- [ ] **Step 4: Implement View and Compare interactions**

Add a View action per result, two-model selection controls, and a Compare button enabled only when exactly two distinct models are selected. Render View and Compare in accessible dialogs over the existing result list; preserve search and price filters after close. Show missing values as “Not available”, not zero. Provide keyboard close via Escape and a clear close button.

- [ ] **Step 5: Run detail/comparison tests**

Run: `python -m pytest tests/test_model_views.py -q`
Expected: PASS for modality rendering, one-time cached fallback, and strict two-model validation.

- [ ] **Step 6: Commit detail and comparison**

```bash
git add price_catalog/routes.py price_catalog/templates/catalog.html price_catalog/static/catalog.js price_catalog/static/style.css tests/test_model_views.py
git commit -m "add model details and side-by-side comparison"
```

## Task 6: Document local setup and run full verification

**Files:**
- Create: `README.md`
- Modify: `.env.example`
- Test: all tests

- [ ] **Step 1: Document setup and secret handling**

Document Python 3.11+, venv/dependency install, required environment variable names and how to export them in the current shell, database location, `python app.py` launch on `127.0.0.1`, login, search/filter/suggest, View, Compare, Refresh, and localhost-only scope. State VPS deployment is future work and Flask development server must not be exposed publicly.

- [ ] **Step 2: Run complete test suite**

Run: `python -m pytest -q`
Expected: PASS all tests, including authentication, cache/refresh, filters/suggestions, detail, and compare.

- [ ] **Step 3: Run app smoke test**

Run: `python -m compileall -q app.py price_catalog && python app.py`
Expected: app starts without syntax/config errors when environment values are set, listens only on `127.0.0.1`, login loads, and catalog works after initial fetch. Stop after manual browser smoke check.

- [ ] **Step 4: Commit setup documentation**

```bash
git add README.md .env.example
git commit -m "document local OpenRouter catalog setup"
```
