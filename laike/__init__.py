"""
laik-e – a Farmer/Producer marketplace.

This file contains the "application factory": a function that builds and
configures the Flask app. Using a factory (instead of one global `app`)
means the tests can create a fresh app with its own temporary database.

Run it with:  flask --app laike run --debug --port 5001
"""
import os
import secrets

from flask import Flask, g, jsonify, render_template, request


def create_app(test_config=None):
    # instance_relative_config=True -> the database lives in the "instance"
    # folder, which is NOT committed to GitHub (see .gitignore).
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        # SECRET_KEY signs the session cookie that remembers who is logged in.
        # If LAIKE_SECRET_KEY is not set, a new random key is made every time
        # the app starts. Cookies signed with the old key no longer match, so
        # restarting the app logs everyone out and the app starts again from
        # the landing page. On a real server, set LAIKE_SECRET_KEY to a fixed
        # secret so users stay logged in when the server restarts.
        SECRET_KEY=os.environ.get("LAIKE_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.path.join(app.instance_path, "laike.sqlite"),
        # Demo mode switches OFF the weekly rules (FR-5 and FR-13) so the app
        # can be tested on any day. Turn it on with: LAIKE_DEMO_MODE=1
        DEMO_MODE=os.environ.get("LAIKE_DEMO_MODE", "0") == "1",
        # Session cookie hardening: JavaScript cannot read it (HttpOnly) and the
        # browser will not send it with requests from other sites (SameSite).
        # Largest request accepted (a 5 MB photo is about 7 MB as text).
        # Anything bigger is refused before it is even read.
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config is not None:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    # Database helpers + the "flask init-db" and "flask seed-db" commands
    from . import db
    db.init_app(app)

    # Load the logged-in user (if any) before every request
    from .auth import home_url, load_logged_in_user, require_json_for_changes
    app.before_request(load_logged_in_user)
    app.before_request(require_json_for_changes)

    # Blueprints group related routes together.
    from . import pages, api, api_admin, api_producer, api_member, api_transporter
    app.register_blueprint(pages.bp)          # HTML pages
    app.register_blueprint(api.bp)            # JSON API: general + accounts
    app.register_blueprint(api_admin.bp)      # JSON API: administrator
    app.register_blueprint(api_producer.bp)   # JSON API: producer
    app.register_blueprint(api_member.bp)     # JSON API: member
    app.register_blueprint(api_transporter.bp)  # JSON API: transporter

    # Values every template can use: the user, their menu and home page.
    from .menus import menu_for

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        return {
            "current_user": user,
            "menu_items": menu_for(user["role"] if user else None),
            "home_link": home_url(user) if user else "/",
        }

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify(error="Not found."), 404
        return render_template("errors/404.html"), 404

    return app
