"""
Authentication (who are you?) and authorisation (what may you see?).

How logging in works in laik-e:
1. The login API checks the email and password against the database.
2. If they are correct, Flask stores the user's id in the SESSION.
   The session is a cookie signed with SECRET_KEY: the browser keeps it,
   but cannot change it without breaking the signature.
3. On every request, load_logged_in_user() reads that id and loads the
   user into g.user. If the user has been blocked in the meantime, they
   are logged out immediately (FR-22).
4. Pages and API routes are protected with @role_required(...).
"""
import functools
import re

from flask import g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

ROLES = ("member", "producer", "transporter", "admin")

# Where each role lands after logging in (and when pressing the logo)
HOME_FOR_ROLE = {
    "member": "/member",
    "producer": "/producer",
    "transporter": "/transporter",
    "admin": "/admin",
}

# Password hashing method.
# Werkzeug's default is "scrypt", but some Python builds (for example the
# Python that comes with macOS) do not include scrypt and crash with
# "module 'hashlib' has no attribute 'scrypt'". PBKDF2 with SHA-256 is
# available in every Python, is a recognised standard for storing passwords
# (NIST SP 800-132, OWASP), and Werkzeug runs it 1,000,000 times per hash
# with a random salt, which makes guessing passwords very slow.
PASSWORD_METHOD = "pbkdf2:sha256"


def hash_password(password):
    return generate_password_hash(password, method=PASSWORD_METHOD)


def password_matches(stored_hash, password):
    return isinstance(password, str) and check_password_hash(stored_hash, password)


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def load_logged_in_user():
    """Runs before every request (registered in create_app)."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is None:
        return

    user = get_db().execute(
        "SELECT id, name, email, phone, role, status FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if user is None or user["status"] == "blocked":
        # The account was deleted or blocked: end the session right away.
        session.clear()
        return
    g.user = user


def require_json_for_changes():
    """
    CSRF protection (runs before every request, registered in create_app).
    A malicious website can make your browser submit a normal HTML form to
    laik-e, and the browser would attach your login cookie. But an HTML form
    can NOT send a JSON body to another site without the browser blocking it.
    So every API request that changes data must be JSON, or it is refused.
    """
    if (request.path.startswith("/api/")
            and request.method in ("POST", "PUT", "PATCH", "DELETE")
            and not request.is_json):
        return jsonify(error="Requests must be sent as JSON."), 415


def home_url(user=None):
    user = user if user is not None else g.get("user")
    return HOME_FOR_ROLE[user["role"]] if user else "/"


def _is_api_request():
    return request.path.startswith("/api/")


def role_required(*roles):
    """
    Protects a page or an API route.

        @role_required()                      -> any logged-in user
        @role_required("producer")            -> producers only
        @role_required("member", "admin")     -> members or admins

    Not logged in  -> pages redirect to the landing page, the API answers 401.
    Wrong role     -> pages show a "not available" page, the API answers 403.
    """
    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                if _is_api_request():
                    return jsonify(error="Please log in first."), 401
                # Not logged in (or the app was restarted): start again from
                # the landing page, which has the Log in and Create account buttons.
                return redirect(url_for("pages.landing"))

            if roles and g.user["role"] not in roles:
                if _is_api_request():
                    return jsonify(error="Your account cannot do this."), 403
                return render_template("errors/403.html"), 403

            return view(*args, **kwargs)
        return wrapped
    return decorator


def safe_next_url(url):
    """
    Only allow redirects to pages of THIS site after login.
    Without this check, a link like /login?next=https://evil.example could
    send the user to a fake site right after they log in ("open redirect").
    """
    if url and url.startswith("/") and not url.startswith("//"):
        return url
    return None


def validate_password(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        return f"The password must be at least {MIN_PASSWORD_LENGTH} characters."
    return None


def validate_email(email):
    if not isinstance(email, str) or not EMAIL_PATTERN.match(email):
        return "Please enter a valid email address."
    return None
