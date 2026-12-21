# Model Price Catalog — OpenRouter & Kie.ai
A private, localhost-first Python app for browsing and comparing model prices from two sources, each on its own page:

- **OpenRouter** (`/`) — chat and agentic models, priced in USD per 1M tokens.
- **Kie.ai** (`/kie`) — image, video, music, 3D, audio, and chat models, priced per the unit Kie.ai bills (per image, per second, per video, per request, per model, per million tokens, …).

Each catalog has its own SQLite cache, refresh button, and last-refreshed timestamp, so searching, suggestions, details, and comparisons do not fetch data repeatedly and one source failing to refresh never affects the other. The top bar switches between the two pages.

## Requirements
- Python 3.11 or newer
- An OpenRouter API key (the Kie.ai page needs no key)

## Install (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
Create a local `.env` file from `.env.example` and fill in the required values. The app loads `.env` from the project root automatically at startup. Values already set in the shell take precedence over `.env` values.
```powershell
Copy-Item .env.example .env
# Edit .env and fill in real values; do not commit it.
```
Alternatively, export values in the PowerShell session:
```powershell
$env:OPENROUTER_API_KEY = "your-openrouter-api-key"
$env:APP_USERNAME = "your-login-name"
$env:APP_PASSWORD = "choose-a-strong-password"
$env:APP_SESSION_SECRET = (python -c "import secrets; print(secrets.token_hex(32))")
$env:APP_PORT = "5000"
$env:SESSION_COOKIE_SECURE = "false"
```
`OPENROUTER_API_KEY`, `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET` are required. `DATABASE` optionally overrides the default database path `instance/models.sqlite3`. `APP_PORT` optionally overrides the listen port, default `5000`. `SESSION_COOKIE_SECURE` defaults to false for localhost over HTTP; enable it when serving the app through HTTPS.
Do not commit real credentials, API keys, or session secrets. `.env` files and the local SQLite `instance/` directory are ignored by Git.

## Install (Linux)
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```
Create a local `.env` file from `.env.example` and fill in the required values (same as above):
```bash
cp .env.example .env
# Edit .env and fill in real values; do not commit it.
```
Alternatively, export values in the shell session:
```bash
export OPENROUTER_API_KEY="your-openrouter-api-key"
export APP_USERNAME="your-login-name"
export APP_PASSWORD="choose-a-strong-password"
export APP_SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export APP_PORT="5000"
export SESSION_COOKIE_SECURE="false"
```
## Run
```powershell
python app.py
```
```bash
# Linux
python app.py
```
Open <http://127.0.0.1:5000> (or the port set in `APP_PORT`). The app binds to `127.0.0.1` only. Sign in with `APP_USERNAME` and `APP_PASSWORD`.

## OpenRouter page (`/`)
On the first visit, the app fetches the OpenRouter model catalog and saves it in SQLite. Later page loads, keyword searches, suggestions, details, and comparisons use cached data. Use **Refresh harga** to fetch and replace the catalog snapshot. If a requested model detail is absent from the cache, the single-model OpenRouter endpoint is fetched once and cached.

Features:
- Search by model ID, name, or description; suggestions appear as you type and come from the local cache.
- Browse results in pages of 25 models; search, filter, and sort reset to page 1 while page navigation preserves the active query and filters.
- Independently filter input and output price ranges and sort by model name or either price.
- View model prices, context length, description, and input/output modalities.
- Select exactly two models for side-by-side comparison.
- Refresh the cached model catalog explicitly.

Input and output prices are shown in USD per million tokens. Models without a price or metadata show `Not available` rather than a fabricated zero.

## Kie.ai page (`/kie`)
`/kie` is a separate catalog beside the OpenRouter page (link `Kie.ai` in the top bar). It reads Kie.ai's public price endpoint (`POST https://api.kie.ai/client/v1/model-pricing/page`, no API key) and stores the result in the `kie_prices` / `kie_state` SQLite tables, so its refresh button, cache, and timestamp are independent of OpenRouter's. Use **Refresh harga Kie.ai** to fetch and replace its snapshot; a failed refresh keeps the previous snapshot.

Because Kie.ai returns one row per price variant, the table shows **one row per model** (about 150 models from ~700 price rows). Each model lists its lowest price per unit it actually has, and the Detail dialog shows the complete variant table: variant label, USD price, unit, credit price, discount, `falPrice`, and a link to the Kie.ai model page. Models whose variants span more than one unit show one price line per unit; a model spanning several types shows all of them.

Features:
- Search by model name, ID, provider, or variant text; suggestions come from the local cache.
- Filter by type (`image`, `video`, `music`, `chat`, `3D`, `audio`), provider, unit, and USD price range; sort by name or lowest price; paginate 25 per page.
- Detail dialog with the full variant list and its units.
- Select exactly two models for side-by-side comparison, including each model's variant list.
- Refresh the cached Kie.ai price list explicitly.

The endpoint behind `/kie` is Kie.ai's internal site API rather than a documented one, so a shape change there shows up as a refresh error with the previous snapshot kept.

## Design system
The visual system lives in two files: [`design.md`](design.md) (genre, theme, typography,
motion, CTA voice) and `price_catalog/static/tokens.css` (every colour, font, space,
motion, radius, shadow, and layer token). `style.css` imports the tokens and references
them by name — no inline colour or font values anywhere. Fonts (Space Grotesk, Geist,
JetBrains Mono) load from Google Fonts, so the first paint needs network access; without
it the pages fall back to the system stack.

## VPS later
VPS deployment is not part of this first version. Do not expose Flask's development server directly to the internet. A future VPS setup should use a production WSGI server behind HTTPS/reverse proxy and enable secure session cookies.
