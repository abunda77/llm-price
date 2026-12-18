# OpenRouter Model Price Catalog — Design

## Intent

A small, private Python web app for browsing model prices available through OpenRouter. A user should be able to find models quickly, compare input/output prices, and avoid repeated catalog requests by using a local database snapshot.

## Goals

- Require a username and password configured through environment variables before accessing the catalog.
- Read the OpenRouter API key from the environment; never expose it to browser code or persist it in the database.
- Display cached model information and prices in a searchable, filterable table.
- Provide live-as-you-type suggestions from the locally cached catalog, without making a network request for each keystroke.
- Open a model detail view with its prices, input modalities, output modalities, and other available metadata.
- Compare exactly two selected models side by side using their available prices and metadata.
- Fetch and update the catalog only on explicit Refresh, except for the first fetch when the cache is empty.
- Clearly show when the catalog was last refreshed and the input/output price units.

## Non-goals / anti-goals

- Public multi-user accounts, registration, roles, password reset, or per-user saved state.
- Calling an LLM to interpret search terms; keyword search is ordinary text matching.
- Automatically polling OpenRouter or fetching on every page load/search.
- Exposing API credentials in HTML/JavaScript or building a general-purpose admin dashboard.

## Approaches considered

1. **Python Flask app, server-side login session, SQLite cache, small client-side JavaScript for table search/suggestions (chosen).** Fits the empty, private Python project; few moving parts, normal login UX, and no separate frontend build system. SQLite is sufficient for a single-user/local deployment.
2. **FastAPI plus a separate SPA and database service.** More flexible for a larger product, but adds frontend/build/deployment complexity with little value for this private catalog.
3. **HTTP Basic Auth instead of a login form.** Simpler to implement, but uses a browser-native credential prompt and less control over the login experience; the user requested the usual username/password flow.

## Proposed behavior

- A login page accepts username and password. The server compares them with environment configuration and creates a signed session on success. A session-signing secret is also provided through the environment. Unauthenticated requests are redirected to login; logout clears the session.
- The main page displays model name/ID, description where available, context length where available, and separate input/output prices. Show prices in a human-readable per-million-token form while retaining source values for accurate filtering.
- Search matches model identifiers/names and descriptive text in the cached catalog. As the user types, a dropdown suggests matching cached models; selecting a suggestion narrows the table. Support mouse selection and keyboard navigation (up/down, Enter, Escape). Search and suggestions never call OpenRouter.
- Each result has a **View** action that opens a detail dialog without leaving the search results. Show input and output modalities, prices, context length, description, and other useful fields present in the cached model record. Normalize the documented modality fields for display while tolerating missing or differently shaped catalog values.
- Users can select exactly two models from search results and choose **Compare**. Show a side-by-side dialog for the two models with input/output prices, input/output modalities, context length, and description where available. Keep the selection limit at two and allow users to return to the result list without losing their search/filter state.
- Input and output prices each have independent minimum/maximum filters. Filters and search combine, and the table can be sorted by either price.
- Refresh makes a server-side request to OpenRouter's model catalog using the environment API key, stores/updates the returned model records (including available modalities and metadata) and prices in SQLite as one refresh operation, and records the refresh time. On failure, keep the previous snapshot and show an error; do not replace good cached data with a partial response. On a new installation with an empty cache, perform a one-time initial fetch so the app is usable; subsequent loads use SQLite until Refresh is explicitly requested.
- OpenRouter documents `GET /api/v1/model/{author}/{slug}` as an optional-auth endpoint returning the same Model object shape as the list endpoint. The UI should normally use cached records for View and Compare; use the single-model endpoint only as a server-side fallback when a model's cached detail record is unavailable, and cache a successful response.

## Constraints and implementation choices

- Python web framework: Flask; storage: SQLite. Reuse the project's existing conventions if any are added before implementation.
- Environment configuration: OpenRouter API key, app username, app password, and session secret. No secret values go in source control.
- The API call and database writes stay server-side. Initial deployment runs on localhost. Keep the app deployable to a VPS later, but VPS setup is out of scope for the first implementation; do not expose Flask's development server directly to the internet. A VPS deployment should use HTTPS through a production server/reverse proxy and secure session-cookie settings.
- Keep the UI responsive on smaller screens; do not introduce a frontend framework unless implementation proves the plain template/JavaScript approach insufficient.

## Left to the builder

Choose exact environment variable names, the current catalog endpoint/response shape, table/pagination strategy for the returned catalog, and minimal styling. Validate and handle missing configuration, API errors, malformed or variant model records, and empty search/filter results. Add tests for authentication, cache use, refresh success/failure, filtering/suggestion behavior, model detail rendering, and exactly-two-model comparison.
