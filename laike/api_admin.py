"""
Administrator API (stories A-1, A-2, A-3 / FR-21, FR-22, FR-23).

Every route in this file is for administrators only. Instead of writing
@role_required("admin") above each route, the check runs once for the
whole blueprint in admin_only() below.
"""
from flask import Blueprint, g, jsonify, request

from .auth import role_required
from .db import get_db

bp = Blueprint("api_admin", __name__, url_prefix="/api/admin")

ROLES = ("member", "producer", "transporter", "admin")
STATUSES = ("active", "blocked")


@bp.before_request
@role_required("admin")
def admin_only():
    """Runs before every route of this blueprint; returns None if allowed."""
    return None


# ------------------------------------------------------------ overview

@bp.get("/stats")
def stats():
    """Numbers for the Overview cards + the newest accounts."""
    db = get_db()
    counts = {row["role"]: row["n"] for row in db.execute(
        "SELECT role, COUNT(*) AS n FROM users GROUP BY role")}
    blocked = db.execute(
        "SELECT COUNT(*) AS n FROM users WHERE status = 'blocked'").fetchone()["n"]
    newest = db.execute(
        "SELECT id, name, role, status, created_at FROM users"
        " ORDER BY created_at DESC, id DESC LIMIT 5").fetchall()

    return jsonify(
        members=counts.get("member", 0),
        producers=counts.get("producer", 0),
        transporters=counts.get("transporter", 0),
        blocked=blocked,
        newest=[dict(row) for row in newest],
    )


# ------------------------------------------------------------ user list

@bp.get("/users")
def list_users():
    """
    FR-21: all users with name, role and status,
    filtered by role and/or status and searched by name or email.

    Example: /api/admin/users?q=elena&role=member&status=active
    """
    q = request.args.get("q", "").strip()[:80]
    role = request.args.get("role", "")
    status = request.args.get("status", "")

    # The query is built from fixed pieces only. The user's text is always
    # passed separately as a "?" parameter, never pasted into the SQL.
    sql = "SELECT id, name, email, role, status FROM users WHERE 1 = 1"
    params = []
    if q:
        sql += " AND (name LIKE ? OR email LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if role in ROLES:
        sql += " AND role = ?"
        params.append(role)
    if status in STATUSES:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY name COLLATE NOCASE"

    users = get_db().execute(sql, params).fetchall()
    return jsonify(users=[dict(u) for u in users])


# ------------------------------------------------------------ user details

def _get_user(user_id):
    return get_db().execute(
        "SELECT id, name, email, phone, role, status, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()


def _activity(user):
    """One line that describes what this user has done on laik-e."""
    db = get_db()
    if user["role"] == "member":
        n = db.execute("SELECT COUNT(*) AS n FROM orders WHERE member_id = ?",
                       (user["id"],)).fetchone()["n"]
        return f"{n} order{'s' if n != 1 else ''} placed"
    if user["role"] == "producer":
        farm = db.execute("SELECT farm_name FROM producer_profiles WHERE user_id = ?",
                          (user["id"],)).fetchone()
        products = db.execute(
            "SELECT COUNT(*) AS n FROM products WHERE producer_id = ? AND is_active = 1",
            (user["id"],)).fetchone()["n"]
        name = farm["farm_name"] if farm else "No farm name"
        return f"{name} · {products} product{'s' if products != 1 else ''}"
    if user["role"] == "transporter":
        n = db.execute(
            "SELECT COUNT(*) AS n FROM sub_orders WHERE transporter_id = ? AND status = 'DELIVERED'",
            (user["id"],)).fetchone()["n"]
        return f"{n} order{'s' if n != 1 else ''} delivered"
    return "Administrator account"


@bp.get("/users/<int:user_id>")
def user_details(user_id):
    user = _get_user(user_id)
    if user is None:
        return jsonify(error="User not found."), 404
    data = dict(user)
    data["phone"] = data["phone"] or ""
    data["activity"] = _activity(user)
    data["is_me"] = user["id"] == g.user["id"]
    return jsonify(data)


# ------------------------------------------------------------ block / unblock

def _set_status(user_id, new_status):
    user = _get_user(user_id)
    if user is None:
        return jsonify(error="User not found."), 404
    # Safety rules, so the platform can never lose its administrators
    if user["id"] == g.user["id"]:
        return jsonify(error="You cannot block your own account."), 400
    if user["role"] == "admin":
        return jsonify(error="Administrator accounts cannot be blocked here."), 400

    db = get_db()
    db.execute("UPDATE users SET status = ? WHERE id = ?", (new_status, user_id))
    db.commit()
    # The blocked user is logged out on their next request (see auth.py).
    return jsonify(id=user_id, status=new_status)


@bp.post("/users/<int:user_id>/block")
def block_user(user_id):
    """FR-22 (the confirmation dialog is shown by the page before this call)."""
    return _set_status(user_id, "blocked")


@bp.post("/users/<int:user_id>/unblock")
def unblock_user(user_id):
    """FR-23"""
    return _set_status(user_id, "active")
