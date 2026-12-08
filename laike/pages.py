"""
HTML pages.

Flask only sends the page "shell" (layout, headings, empty lists).
The JavaScript in static/js/pages/ then calls the JSON API with fetch()
and fills the page with data. This keeps the frontend in JavaScript,
as the assessment asks.
"""
from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def landing():
    return render_template("public/index.html")
