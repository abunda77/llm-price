from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, url_for

from .kieai import KieAiError, fetch_prices
from .routes import login_required
from .storage import (
    get_kie_filters,
    get_kie_model,
    get_kie_refresh_time,
    get_kie_suggestions,
    query_kie_models,
    replace_kie_prices,
)

kie_bp = Blueprint("kie", __name__)
PER_PAGE = 25


def _database() -> str:
    return str(current_app.config["DATABASE"])


def _refresh_kie_prices() -> str | None:
    try:
        prices = fetch_prices()
        if not prices:
            return "Kie.ai returned an empty price list"
        refreshed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
            "+00:00", "Z"
        )
        replace_kie_prices(_database(), prices, refreshed_at)
    except KieAiError as exc:
        return str(exc)
    except Exception:
        return "Unable to save the Kie.ai price list"
    return None


def _ensure_initial_prices() -> str | None:
    if get_kie_refresh_time(_database()) is None:
        return _refresh_kie_prices()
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
    # Kie.ai prices are already USD per unit (per image, per second, per 1M tokens, ...).
    return value


def _filtered_models():
    return query_kie_models(
        _database(),
        query=request.args.get("q", "").strip(),
        interface_type=request.args.get("interface_type", "").strip(),
        provider=request.args.get("provider", "").strip(),
        unit=request.args.get("unit", "").strip(),
        price_min=_price_filter("price_min"),
        price_max=_price_filter("price_max"),
        sort=request.args.get("sort", "name"),
    )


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
    keys = (
        "id",
        "name",
        "provider",
        "types",
        "units",
        "lowest",
        "cheapest_price",
        "variant_count",
    )
    payload = {key: model[key] for key in keys}
    if "variants" in model:
        payload["variants"] = [
            {
                "variant": variant["variant"],
                "interface_type": variant["interface_type"],
                "usd_price": variant["usd_price"],
                "credit_price": variant["credit_price"],
                "credit_unit": variant["credit_unit"],
                "canonical_unit": variant["canonical_unit"],
                "discount_rate": variant["discount_rate"],
                "fal_price": variant["fal_price"],
                "anchor": variant["anchor"],
            }
            for variant in model["variants"]
        ]
    return payload


@kie_bp.app_template_filter("kie_price")
def kie_price(value):
    if value is None:
        return "Not available"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError):
        return "Not available"
    text = format(amount, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"${text}"


@kie_bp.get("/kie")
@login_required
def index():
    error = _ensure_initial_prices()
    if error:
        return f"Unable to load Kie.ai price list: {error}", 502
    try:
        pagination = _paginate_models(_filtered_models())
    except ValueError as exc:
        return str(exc), 400
    filters = {
        name: request.args.get(name, "")
        for name in ("q", "interface_type", "provider", "unit", "price_min", "price_max")
    }
    return render_template(
        "kie.html",
        models=pagination["models"],
        refreshed_at=get_kie_refresh_time(_database()),
        filters=filters,
        options=get_kie_filters(_database()),
        sort=request.args.get("sort", "name"),
        page=pagination["page"],
        pages=pagination["pages"],
        total=pagination["total"],
        per_page=pagination["per_page"],
        range_start=pagination["range_start"],
        range_end=pagination["range_end"],
    )


@kie_bp.get("/kie/api/models")
@login_required
def models_api():
    try:
        pagination = _paginate_models(_filtered_models())
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(
        {
            "models": [_model_payload(model) for model in pagination["models"]],
            "page": pagination["page"],
            "pages": pagination["pages"],
            "total": pagination["total"],
            "per_page": pagination["per_page"],
            "refreshed_at": get_kie_refresh_time(_database()),
        }
    )


@kie_bp.get("/kie/api/models/<path:model_id>")
@login_required
def model_detail(model_id: str):
    record = get_kie_model(_database(), model_id)
    if record is None:
        return jsonify({"error": "Model Kie.ai tidak ada di cache"}), 404
    return jsonify(_model_payload(record))


@kie_bp.get("/kie/api/compare")
@login_required
def compare_models():
    model_ids = request.args.getlist("model_id")
    if len(model_ids) != 2 or model_ids[0] == model_ids[1]:
        return jsonify({"error": "Select exactly two different models"}), 400
    models = [get_kie_model(_database(), model_id) for model_id in model_ids]
    if any(model is None for model in models):
        return jsonify({"error": "Both models must be in the cached catalog"}), 400
    return jsonify({"models": [_model_payload(model) for model in models]})


@kie_bp.get("/kie/api/suggest")
@login_required
def suggest():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])
    models = get_kie_suggestions(_database(), query, limit=10)
    return jsonify(
        [
            {"id": model["id"], "name": model["name"], "description": model["description"]}
            for model in models
        ]
    )

@kie_bp.post("/kie/refresh")
@login_required
def refresh():
    error = _refresh_kie_prices()
    if error:
        return f"Unable to refresh Kie.ai price list: {error}", 502
    return redirect(url_for("kie.index"))
