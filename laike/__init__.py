"""
laik-e – a Farmer/Producer marketplace.

This file contains the "application factory": a function that builds and
configures the Flask app. Using a factory (instead of one global `app`)
means the tests can create a fresh app with its own temporary database.

Run it with:  flask --app laike run --debug
"""
import os

from flask import Flask


def create_app(test_config=None):
    # instance_relative_config=True -> the database lives in the "instance"
    # folder, which is NOT committed to GitHub (see .gitignore).
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        # SECRET_KEY signs the session cookie that remembers who is logged in.
        # The default is only for development; set LAIKE_SECRET_KEY in production.
        SECRET_KEY=os.environ.get("LAIKE_SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "laike.sqlite"),
        # Demo mode switches OFF the weekly rules (FR-5 and FR-13) so the app
        # can be tested on any day. Turn it on with: LAIKE_DEMO_MODE=1
        DEMO_MODE=os.environ.get("LAIKE_DEMO_MODE", "0") == "1",
        # Session cookie hardening: JavaScript cannot read it (HttpOnly) and the
        # browser will not send it with requests from other sites (SameSite).
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config is not None:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    # Database helpers + the "flask init-db" and "flask seed-db" commands
    from . import db
    db.init_app(app)

    # Blueprints group related routes together.
    from . import pages, api
    app.register_blueprint(pages.bp)   # HTML pages
    app.register_blueprint(api.bp)     # JSON API used by the JavaScript

    # Makes "menu_items" available in every template (the side menu).
    from .menus import menu_for

    @app.context_processor
    def inject_menu():
        return {"menu_items": menu_for(None)}

    return app
