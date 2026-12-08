"""
JSON API.

Every URL here starts with /api and returns JSON, never HTML.
The pages' JavaScript calls these with fetch(). More routes are added
feature by feature (auth, products, orders, ...).
"""
from flask import Blueprint, jsonify

from . import schedule

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.get("/week")
def week():
    """Where we are in the weekly cycle (used by the landing page)."""
    return jsonify(schedule.week_status())
