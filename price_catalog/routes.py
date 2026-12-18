from __future__ import annotations

import hmac
from datetime import datetime, timezone
from functools import wraps
from typing import Callable, TypeVar

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from .openrouter import OpenRouterError, fetch_models
from .storage import get_refresh_time, replace_catalog

bp = Blueprint("catalog", __name__)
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


@bp.get("/")
@login_required
def index():
    if get_refresh_time(current_app.config["DATABASE"]) is None:
        error = _refresh_catalog()
        if error:
            return f"Unable to load model catalog: {error}", 502
    return "Catalog"


@bp.post("/refresh")
@login_required
def refresh():
    error = _refresh_catalog()
    if error:
        return f"Unable to refresh model catalog: {error}", 502
    return redirect(url_for("catalog.index"))
