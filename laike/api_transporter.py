"""
Transporter API (stories T-1, T-2, T-3 / FR-17 to FR-20).

The life of a sub-order, and who moves it on:

    PENDING --producer--> READY --transporter--> PICKED_UP --transporter--> DELIVERED

- Transporters never see PENDING orders (FR-17): they are not ready yet.
- Any transporter can pick up a READY order; from then on it is theirs
  (sub_orders.transporter_id), and only they can mark it delivered.
- Every change is one UPDATE on the single status column, so producer,
  member and transporter always see the same status (FR-20, NFR-5).
"""
from flask import Blueprint, g, jsonify

from .auth import role_required
from .db import get_db

bp = Blueprint("api_transporter", __name__, url_prefix="/api/transporter")


@bp.before_request
@role_required("transporter")
def transporter_only():
    return None


# Columns shared by the lists below
ORDER_COLUMNS = """
    so.id, so.status, so.transporter_id, so.delivered_at,
    u.id AS producer_id, u.name AS producer_name,
    pr.farm_name, pr.location, pr.latitude, pr.longitude,
    pp.id AS pickup_id, pp.name AS pickup_name, pp.address AS pickup_address,
    pp.hours AS pickup_hours,
    (SELECT COUNT(*) FROM order_items oi WHERE oi.sub_order_id = so.id) AS item_count
"""
ORDER_JOINS = """
    FROM sub_orders so
    JOIN orders o ON o.id = so.order_id
    JOIN users u ON u.id = so.producer_id
    JOIN producer_profiles pr ON pr.user_id = u.id
    JOIN pickup_points pp ON pp.id = o.pickup_point_id
"""


def _ready_orders():
    return get_db().execute(
        f"SELECT {ORDER_COLUMNS} {ORDER_JOINS} WHERE so.status = 'READY'"
        " ORDER BY u.name COLLATE NOCASE, so.id").fetchall()


def _my_transit_orders():
    """Picked up by me and not delivered yet, plus what I delivered today."""
    return get_db().execute(
        f"""SELECT {ORDER_COLUMNS} {ORDER_JOINS}
             WHERE so.transporter_id = ?
               AND (so.status = 'PICKED_UP'
                    OR (so.status = 'DELIVERED' AND date(so.delivered_at) = date('now')))
             ORDER BY pp.id, so.status DESC, so.id""",
        (g.user["id"],)).fetchall()


# ------------------------------------------------------------- Friday route (TR-01)

@bp.get("/dashboard")
def dashboard():
    ready = _ready_orders()
    transit = [o for o in _my_transit_orders() if o["status"] == "PICKED_UP"]
    return jsonify(
        driver=g.user["name"],
        ready_orders=len(ready),
        farms=len({o["producer_id"] for o in ready}),
        in_transit=len(transit),
        pickup_points=len({o["pickup_id"] for o in ready + transit}),
    )


# ------------------------------------------------------------- ready orders (TR-02, FR-17)

@bp.get("/ready")
def ready_by_farm():
    """
    FR-17 / T-1: only READY orders, grouped by farm, each one showing
    the pick-up point it goes to.
    """
    farms = {}
    for o in _ready_orders():
        farm = farms.setdefault(o["producer_id"], {
            "producer_id": o["producer_id"], "producer_name": o["producer_name"],
            "farm_name": o["farm_name"], "location": o["location"],
            "latitude": o["latitude"], "longitude": o["longitude"], "orders": []})
        farm["orders"].append({
            "id": o["id"], "status": o["status"], "item_count": o["item_count"],
            "pickup_name": o["pickup_name"], "pickup_address": o["pickup_address"]})
    return jsonify(farms=list(farms.values()))


# ------------------------------------------------------------- in transit (TR-04)

@bp.get("/transit")
def in_transit():
    """My picked-up orders, grouped by the pick-up point they go to."""
    points = {}
    for o in _my_transit_orders():
        point = points.setdefault(o["pickup_id"], {
            "pickup_id": o["pickup_id"], "name": o["pickup_name"],
            "address": o["pickup_address"], "hours": o["pickup_hours"], "orders": []})
        point["orders"].append({
            "id": o["id"], "status": o["status"], "farm_name": o["farm_name"],
            "item_count": o["item_count"]})
    return jsonify(points=list(points.values()))


# ------------------------------------------------------------- one order (TR-03)

def _visible_order(sub_order_id):
    """A READY order (anyone may collect it) or one I picked up."""
    return get_db().execute(
        f"""SELECT {ORDER_COLUMNS} {ORDER_JOINS}
             WHERE so.id = ? AND (so.status = 'READY' OR so.transporter_id = ?)""",
        (sub_order_id, g.user["id"])).fetchone()


@bp.get("/orders/<int:sub_order_id>")
def order_details(sub_order_id):
    order = _visible_order(sub_order_id)
    if order is None:
        return jsonify(error="Order not found."), 404
    items = get_db().execute(
        "SELECT product_name, unit, quantity FROM order_items WHERE sub_order_id = ? ORDER BY id",
        (sub_order_id,)).fetchall()
    data = dict(order)
    data["items"] = [dict(i) for i in items]
    data["mine"] = order["transporter_id"] == g.user["id"]
    return jsonify(data)


# ------------------------------------------------------------- status changes (FR-18, FR-19)

def _pick_up(where_sql, params):
    """
    READY -> PICKED_UP. "AND status = 'READY'" inside the UPDATE makes it
    safe if two drivers tap at the same moment: only one of them changes
    the row; the other gets 0 rows back.
    """
    db = get_db()
    changed = db.execute(
        f"""UPDATE sub_orders
               SET status = 'PICKED_UP', transporter_id = ?, picked_up_at = CURRENT_TIMESTAMP
             WHERE status = 'READY' AND {where_sql}""",
        (g.user["id"], *params)).rowcount
    db.commit()
    return changed


@bp.post("/orders/<int:sub_order_id>/pickup")
def pick_up_one(sub_order_id):
    """FR-18 / T-2: one click from READY to PICKED UP."""
    if _visible_order(sub_order_id) is None:
        return jsonify(error="Order not found."), 404
    if _pick_up("id = ?", (sub_order_id,)) == 0:
        return jsonify(error="This order is not ready to be picked up."), 409
    return jsonify(id=sub_order_id, status="PICKED_UP")


@bp.post("/farms/<int:producer_id>/pickup")
def pick_up_farm(producer_id):
    """"Picked up all": every READY order at one farm, in one click."""
    changed = _pick_up("producer_id = ?", (producer_id,))
    if changed == 0:
        return jsonify(error="There are no ready orders at this farm."), 409
    return jsonify(producer_id=producer_id, picked_up=changed)


@bp.post("/orders/<int:sub_order_id>/deliver")
def deliver(sub_order_id):
    """FR-19 / T-3: PICKED UP -> DELIVERED, only by the driver who picked it up."""
    db = get_db()
    changed = db.execute(
        """UPDATE sub_orders SET status = 'DELIVERED', delivered_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'PICKED_UP' AND transporter_id = ?""",
        (sub_order_id, g.user["id"])).rowcount
    db.commit()
    if changed == 0:
        if _visible_order(sub_order_id) is None:
            return jsonify(error="Order not found."), 404
        return jsonify(error="Only an order you have picked up can be marked as delivered."), 409
    return jsonify(id=sub_order_id, status="DELIVERED")
