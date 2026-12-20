from __future__ import annotations

import hmac
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
from typing import Callable, TypeVar

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from .openrouter import OpenRouterError, fetch_full_description, fetch_model, fetch_models
from .storage import cache_model, get_model, get_refresh_time, query_models, replace_catalog

bp = Blueprint("catalog", __name__)
PER_PAGE = 25
View = TypeVar("View", bound=Callable[..., object])


def login_required(view: View) -> View:
    @wraps(view)
    def wrapped(*args: object, **kwargs: object):
        if not session.get("authenticated"):
            return redirect(url_for("catalog.login"))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        configured_username = str(current_app.config["APP_USERNAME"])
        configured_password = str(current_app.config["APP_PASSWORD"])
        valid_username = hmac.compare_digest(
            username.encode("utf-8"), configured_username.encode("utf-8")
        )
        valid_password = hmac.compare_digest(
            password.encode("utf-8"), configured_password.encode("utf-8")
        )
        if valid_username and valid_password:
            session.clear()
            session["authenticated"] = True
            return redirect(url_for("catalog.index"))
        return render_template("login.html", error="Invalid username or password"), 401

    return render_template("login.html", error=None)


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("catalog.login"))


def _refresh_catalog() -> str | None:
    try:
        models = fetch_models(str(current_app.config["OPENROUTER_API_KEY"]))
        if not models:
            return "OpenRouter returned an empty model catalog"
        refreshed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
            "+00:00", "Z"
        )
        replace_catalog(current_app.config["DATABASE"], models, refreshed_at)
    except OpenRouterError as exc:
        return str(exc)
    except Exception:
        return "Unable to save the OpenRouter model catalog"
    return None


def _price_filter(name: str) -> Decimal | None:
    raw = request.args.get(name, "").strip()
    if not raw:
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid price filter: {name}") from exc
    if not value.is_finite():
        raise ValueError(f"Invalid price filter: {name}")
    # The UI accepts USD per million tokens; the database stores USD per token.
    return value / Decimal(1_000_000)


def _filtered_models():
    return query_models(
        current_app.config["DATABASE"],
        query=request.args.get("q", "").strip(),
        input_min=_price_filter("input_min"),
        input_max=_price_filter("input_max"),
        output_min=_price_filter("output_min"),
        output_max=_price_filter("output_max"),
    )


def _sort_models(models):
    sort = request.args.get("sort", "name")
    if sort == "input":
        field = "prompt_price"
    elif sort == "output":
        field = "completion_price"
    else:
        return sorted(models, key=lambda model: (model["name"].casefold(), model["id"]))

    def key(model):
        try:
            price = Decimal(model[field]) if model[field] is not None else None
        except InvalidOperation:
            price = None
        return (price is None, price or Decimal(0), model["name"].casefold())

    return sorted(models, key=key)


def _paginate_models(models):
    total = len(models)
    pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    try:
        page = int(request.args.get("page", "1"))
    except (TypeError, ValueError):
        page = 1
    page = min(max(page, 1), pages)
    start = (page - 1) * PER_PAGE
    return {
        "models": models[start : start + PER_PAGE],
        "page": page,
        "pages": pages,
        "total": total,
        "per_page": PER_PAGE,
        "range_start": start + 1 if total else 0,
        "range_end": min(start + PER_PAGE, total),
    }


def _model_payload(model):
    return {
        key: model[key]
        for key in (
            "id",
            "name",
            "description",
            "context_length",
            "prompt_price",
            "completion_price",
            "input_modalities",
            "output_modalities",
        )
    }


def _ensure_initial_catalog() -> str | None:
    if get_refresh_time(current_app.config["DATABASE"]) is None:
        return _refresh_catalog()
    return None


@bp.app_template_filter("price_per_million")
def price_per_million(value):
    if value is None:
        return "Not available"
    try:
        amount = Decimal(value) * Decimal(1_000_000)
    except InvalidOperation:
        return "Not available"
    return f"${amount:,.2f}"


@bp.get("/")
@login_required
def index():
    error = _ensure_initial_catalog()
    if error:
        return f"Unable to load model catalog: {error}", 502
    try:
        pagination = _paginate_models(_sort_models(_filtered_models()))
    except ValueError as exc:
        return str(exc), 400
    filters = {name: request.args.get(name, "") for name in ("q", "input_min", "input_max", "output_min", "output_max")}
    return render_template(
        "catalog.html",
        models=pagination["models"],
        refreshed_at=get_refresh_time(current_app.config["DATABASE"]),
        filters=filters,
        sort=request.args.get("sort", "name"),
        page=pagination["page"],
        pages=pagination["pages"],
        total=pagination["total"],
        per_page=pagination["per_page"],
        range_start=pagination["range_start"],
        range_end=pagination["range_end"],
    )


@bp.get("/api/models")
@login_required
def models_api():
    try:
        pagination = _paginate_models(_sort_models(_filtered_models()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(
        {
            "models": [_model_payload(model) for model in pagination["models"]],
            "page": pagination["page"],
            "pages": pagination["pages"],
            "total": pagination["total"],
            "per_page": pagination["per_page"],
            "refreshed_at": get_refresh_time(current_app.config["DATABASE"]),
        }
    )


@bp.get("/api/models/<path:model_id>")
@login_required
def model_detail(model_id: str):
    record = get_model(current_app.config["DATABASE"], model_id)
    if record is None:
        try:
            record = fetch_model(str(current_app.config["OPENROUTER_API_KEY"]), model_id)
            if record["id"] != model_id:
                return jsonify({"error": "Model detail did not match the requested ID"}), 502
            cache_model(current_app.config["DATABASE"], record)
        except OpenRouterError as exc:
            return jsonify({"error": str(exc)}), 502
    if (record["description"] or "").rstrip().endswith("..."):
        try:
            full = fetch_full_description(model_id)
        except OpenRouterError:
            full = None
        if full:
            record = {**record, "description": full}
            cache_model(current_app.config["DATABASE"], record)
    return jsonify(_model_payload(record))


@bp.get("/api/compare")
@login_required
def compare_models():
    model_ids = request.args.getlist("model_id")
    if len(model_ids) != 2 or model_ids[0] == model_ids[1]:
        return jsonify({"error": "Select exactly two different models"}), 400
    models = [get_model(current_app.config["DATABASE"], model_id) for model_id in model_ids]
    if any(model is None for model in models):
        return jsonify({"error": "Both models must be in the cached catalog"}), 400
    return jsonify({"models": [_model_payload(model) for model in models]})


@bp.get("/api/suggest")
@login_required
def suggest():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])
    models = query_models(current_app.config["DATABASE"], query=query)[:10]
    return jsonify(
        [
            {"id": model["id"], "name": model["name"], "description": model["description"]}
            for model in models
        ]
    )


@bp.post("/refresh")
@login_required
def refresh():
    error = _refresh_catalog()
    if error:
        return f"Unable to refresh model catalog: {error}", 502
    return redirect(url_for("catalog.index"))
