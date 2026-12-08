"""
JSON API.

Every URL here starts with /api and returns JSON, never HTML.
The pages' JavaScript calls these with fetch().

This file holds the general routes and the account routes
(register, login, logout, profile). Feature routes are added
step by step.
"""
from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import schedule
from .auth import (home_url, role_required, safe_next_url,
                   validate_email, validate_password)
from .db import get_db

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.before_request
def require_json_for_changes():
    """
    CSRF protection.
    A malicious website can make your browser submit a normal HTML form to
    laik-e, and the browser would attach your login cookie. But an HTML form
    can NOT send a JSON body to another site without the browser blocking it.
    So every request that changes data must be JSON, or it is refused.
    """
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not request.is_json:
        return jsonify(error="Requests must be sent as JSON."), 415


def _json():
    """The request body as a dictionary (empty if missing or invalid)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _text(data, key, max_length=200):
    """A trimmed text field from the request, or '' if missing."""
    value = data.get(key)
    return value.strip()[:max_length] if isinstance(value, str) else ""


def _login(user_id):
    # Clear the old session first, so an attacker cannot plant a session
    # before the user logs in and reuse it afterwards (session fixation).
    session.clear()
    session["user_id"] = user_id


# ---------------------------------------------------------------- general

@bp.get("/week")
def week():
    """Where we are in the weekly cycle (used by the landing page)."""
    return jsonify(schedule.week_status())


# ---------------------------------------------------------------- accounts

@bp.post("/auth/register")
def register():
    """
    Create a member or producer account (stories P-1, M-1).
    Transporter and admin accounts are created by laik-e, so those roles
    are refused here even if someone edits the request by hand.
    """
    data = _json()
    role = data.get("role")
    name = _text(data, "name", 80)
    email = _text(data, "email", 120).lower()
    password = data.get("password")
    farm_name = _text(data, "farm_name", 80)
    location = _text(data, "location", 80)

    if role not in ("member", "producer"):
        return jsonify(error="You can join as a member or a producer."), 400
    if len(name) < 2:
        return jsonify(error="Please enter your full name."), 400
    error = validate_email(email) or validate_password(password)
    if error:
        return jsonify(error=error), 400
    if role == "producer" and len(farm_name) < 2:
        return jsonify(error="Please enter the name of your farm."), 400

    db = get_db()
    exists = db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
    if exists:
        return jsonify(error="An account with this email already exists."), 409

    user_id = db.execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
        (name, email, generate_password_hash(password), role),
    ).lastrowid
    if role == "producer":
        db.execute(
            "INSERT INTO producer_profiles (user_id, farm_name, location) VALUES (?, ?, ?)",
            (user_id, farm_name, location or None),
        )
    db.commit()

    _login(user_id)
    return jsonify(redirect=home_url({"role": role})), 201


@bp.post("/auth/login")
def login():
    """FR-1: log in with a valid email and password."""
    data = _json()
    email = _text(data, "email", 120).lower()
    password = data.get("password")

    user = get_db().execute(
        "SELECT id, role, status, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()

    # The same message for "no such email" and "wrong password", so nobody
    # can use the login form to find out which emails have an account.
    if user is None or not isinstance(password, str) \
            or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Wrong email or password. Try again."), 401

    # FR-22: a blocked user cannot log in
    if user["status"] == "blocked":
        return jsonify(error="This account has been blocked. "
                             "Please contact laik-e support."), 403

    _login(user["id"])
    next_url = safe_next_url(data.get("next"))
    return jsonify(redirect=next_url or home_url(user))


@bp.post("/auth/logout")
def logout():
    session.clear()
    return jsonify(redirect="/")


@bp.get("/me")
@role_required()
def me():
    """The logged-in user's own details (profile page)."""
    u = g.user
    return jsonify(id=u["id"], name=u["name"], email=u["email"],
                   phone=u["phone"] or "", role=u["role"], home=home_url())


@bp.put("/me")
@role_required()
def update_me():
    """Profile page: change name, email, phone and (optionally) password."""
    data = _json()
    name = _text(data, "name", 80)
    email = _text(data, "email", 120).lower()
    phone = _text(data, "phone", 30)
    new_password = data.get("new_password") or ""
    current_password = data.get("current_password") or ""

    if len(name) < 2:
        return jsonify(error="Please enter your full name."), 400
    error = validate_email(email)
    if error:
        return jsonify(error=error), 400

    db = get_db()
    taken = db.execute(
        "SELECT 1 FROM users WHERE email = ? AND id != ?", (email, g.user["id"])
    ).fetchone()
    if taken:
        return jsonify(error="An account with this email already exists."), 409

    if new_password:
        # Ask for the current password, so someone who finds your phone
        # unlocked and logged in cannot lock you out of your account.
        stored = db.execute("SELECT password_hash FROM users WHERE id = ?",
                            (g.user["id"],)).fetchone()
        if not check_password_hash(stored["password_hash"], current_password):
            return jsonify(error="Your current password is not correct."), 400
        error = validate_password(new_password)
        if error:
            return jsonify(error=error), 400
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                   (generate_password_hash(new_password), g.user["id"]))

    db.execute("UPDATE users SET name = ?, email = ?, phone = ? WHERE id = ?",
               (name, email, phone or None, g.user["id"]))
    db.commit()
    return jsonify(message="Your changes have been saved.")
