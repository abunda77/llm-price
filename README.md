# OpenRouter Model Price Catalog

A private, localhost-first Python app for browsing and comparing OpenRouter model prices. The catalog is stored in SQLite so searches and suggestions do not fetch model data repeatedly.

## Requirements

- Python 3.11 or newer
- An OpenRouter API key

## Install (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set the required environment variables in the same PowerShell session. `.env.example` is a reference; the app reads process environment variables and does not load a `.env` file automatically.

```powershell
$env:OPENROUTER_API_KEY = "your-openrouter-api-key"
$env:APP_USERNAME = "your-login-name"
$env:APP_PASSWORD = "choose-a-strong-password"
$env:APP_SESSION_SECRET = (python -c "import secrets; print(secrets.token_hex(32))")
$env:SESSION_COOKIE_SECURE = "false"
```

`OPENROUTER_API_KEY`, `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET` are required. `DATABASE` optionally overrides the default database path `instance/models.sqlite3`. `SESSION_COOKIE_SECURE` defaults to false for localhost over HTTP; enable it when serving the app through HTTPS.

Do not commit real credentials, API keys, or session secrets. `.env` files and the local SQLite `instance/` directory are ignored by Git.

## Run

```powershell
python app.py
```

Open <http://127.0.0.1:5000>. The app binds to `127.0.0.1` only. Sign in with `APP_USERNAME` and `APP_PASSWORD`.

On the first visit, the app fetches the OpenRouter model catalog and saves it in SQLite. Later page loads, keyword searches, suggestions, details, and comparisons use cached data. Use **Refresh harga** to fetch and replace the catalog snapshot. If a requested model detail is absent from the cache, the single-model OpenRouter endpoint is fetched once and cached.

## Features

- Search by model ID, name, or description; suggestions appear as you type and come from the local cache.
- Independently filter input and output price ranges and sort by model name or either price.
- View model prices, context length, description, and input/output modalities.
- Select exactly two models for side-by-side comparison.
- Refresh the cached model catalog explicitly.

Input and output prices are shown in USD per million tokens. Models without a price or metadata show `Not available` rather than a fabricated zero.

## VPS later

VPS deployment is not part of this first version. Do not expose Flask's development server directly to the internet. A future VPS setup should use a production WSGI server behind HTTPS/reverse proxy and enable secure session cookies.
