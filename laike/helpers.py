"""Small helpers shared by the API files."""
from flask import request


def json_body():
    """The request body as a dictionary (empty if missing or invalid)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text_field(data, key, max_length=200):
    """A trimmed text field from the request, or '' if missing."""
    value = data.get(key)
    return value.strip()[:max_length] if isinstance(value, str) else ""
