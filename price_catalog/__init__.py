from __future__ import annotations

import os

from flask import Flask

from .config import load_config, load_env_file


def create_app(test_config: dict[str, object] | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE="instance/models.sqlite3",
        APP_PORT=5000,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=False,
    )

    if test_config is None:
        load_env_file()
        app.config.update(load_config(os.environ))
    else:
        app.config.update(test_config)
        missing = [
            key
            for key in ("SECRET_KEY", "OPENROUTER_API_KEY", "APP_USERNAME", "APP_PASSWORD")
            if not app.config.get(key)
        ]
        if missing:
            raise ValueError(
                "Missing required app configuration: " + ", ".join(missing)
            )

    from .kie_routes import kie_bp
    from .routes import bp
    from .storage import ensure_kie_tables, init_db

    app.register_blueprint(bp)
    app.register_blueprint(kie_bp)
    init_db(str(app.config["DATABASE"]))
    ensure_kie_tables(str(app.config["DATABASE"]))
    return app
