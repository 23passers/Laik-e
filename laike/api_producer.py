"""
Producer API (stories P-1, P-2, P-3 / FR-3 to FR-8).

Every route here is for producers only (checked once in producer_only()),
and every query is limited to the logged-in producer's OWN products and
orders: "WHERE producer_id = ?" with g.user["id"]. A producer who changes
an id in the address to another producer's product gets "not found",
exactly as if it did not exist.
"""
from flask import Blueprint, g, jsonify, request

from . import schedule
from .auth import role_required
from .db import get_db
from .helpers import json_body, text_field

bp = Blueprint("api_producer", __name__, url_prefix="/api/producer")

UNITS = ("kg", "piece", "bunch", "litre", "jar", "dozen")
MAX_PRICE_CENTS = 1_000_000          # €10,000: anything above is a typing mistake
MAX_STOCK = 100_000


@bp.before_request
@role_required("producer")
def producer_only():
    return None


def short_name(full_name):
    """'Elena Papazekou' -> 'Elena P.' The producer does not need more
    of the member's personal data than that (data minimisation)."""
    parts = full_name.split()
    if len(parts) < 2:
        return full_name
    return f"{parts[0]} {parts[-1][0]}."


# ------------------------------------------------------------- dashboard

@bp.get("/dashboard")
def dashboard():
    """PR-01: greeting, publishing window, numbers, and what to pack."""
    db = get_db()
    me = g.user["id"]

    pending = db.execute(
        "SELECT COUNT(*) AS n FROM sub_orders WHERE producer_id = ? AND status = 'PENDING'",
        (me,)).fetchone()["n"]
    listed = db.execute(
        "SELECT COUNT(*) AS n FROM products WHERE producer_id = ? AND is_active = 1",
        (me,)).fetchone()["n"]

    # "This week": everything ordered that has not left the farm yet,
    # added up per product (SUM + GROUP BY), e.g. Tomatoes 4 kg.
    this_week = db.execute(
        """SELECT oi.product_name AS name, oi.unit, c.name AS category,
                  SUM(oi.quantity) AS quantity
             FROM order_items oi
             JOIN sub_orders so ON so.id = oi.sub_order_id
             LEFT JOIN products p ON p.id = oi.product_id
             LEFT JOIN categories c ON c.id = p.category_id
            WHERE so.producer_id = ? AND so.status IN ('PENDING', 'READY')
            GROUP BY oi.product_name, oi.unit, c.name
            ORDER BY quantity DESC""",
        (me,)).fetchall()

    return jsonify(
        first_name=g.user["name"].split()[0],
        publishing_open=schedule.publishing_open(),
        demo_mode=schedule.demo_mode(),
        pending_orders=pending,
        products_listed=listed,
        this_week=[dict(r) for r in this_week],
    )


# ------------------------------------------------------------- products

PRODUCT_COLUMNS = """p.id, p.name, p.description, p.price_cents, p.unit, p.stock,
                     p.category_id, c.name AS category"""


@bp.get("/products")
def list_products():
    """PR-02: the producer's own products (removed ones are hidden)."""
    rows = get_db().execute(
        f"""SELECT {PRODUCT_COLUMNS} FROM products p
             JOIN categories c ON c.id = p.category_id
            WHERE p.producer_id = ? AND p.is_active = 1
            ORDER BY p.name COLLATE NOCASE""",
        (g.user["id"],)).fetchall()
    return jsonify(products=[dict(r) for r in rows],
                   publishing_open=schedule.publishing_open())


def _own_product(product_id):
    """The product, only if it belongs to the logged-in producer."""
    return get_db().execute(
        f"""SELECT {PRODUCT_COLUMNS} FROM products p
             JOIN categories c ON c.id = p.category_id
            WHERE p.id = ? AND p.producer_id = ? AND p.is_active = 1""",
        (product_id, g.user["id"])).fetchone()


@bp.get("/products/<int:product_id>")
def get_product(product_id):
    product = _own_product(product_id)
    if product is None:
        return jsonify(error="Product not found."), 404
    return jsonify(dict(product))


def _read_product_form(data):
    """
    Checks the form (FR-3: all details in one form) and returns
    (values, None) or (None, error message). The browser checks the same
    things, but the server must check again: browser checks can be skipped.
    """
    name = text_field(data, "name", 80)
    description = text_field(data, "description", 500)
    unit = data.get("unit")

    if len(name) < 2:
        return None, "Please enter the product name."

    try:
        category_id = int(data.get("category_id"))
    except (TypeError, ValueError):
        return None, "Please choose a category."
    if not get_db().execute("SELECT 1 FROM categories WHERE id = ?",
                            (category_id,)).fetchone():
        return None, "Please choose a category."

    # Accept "2.20", "2,20" (Greek keyboards) or the number 2.2
    try:
        price = float(str(data.get("price", "")).replace(",", "."))
    except ValueError:
        return None, "Please enter a price, for example 2.20."
    price_cents = round(price * 100)
    if price_cents < 1 or price_cents > MAX_PRICE_CENTS:
        return None, "The price must be between €0.01 and €10,000."

    if unit not in UNITS:
        return None, "Please choose a unit."

    try:
        stock = int(str(data.get("stock", "")))
    except ValueError:
        return None, "Please enter the stock as a whole number."
    if stock < 0 or stock > MAX_STOCK:
        return None, "The stock must be between 0 and 100,000."

    return {
        "name": name, "description": description or None,
        "category_id": category_id, "price_cents": price_cents,
        "unit": unit, "stock": stock,
    }, None


def _publishing_closed():
    """FR-5: products can only be published (added or changed) Mon–Tue."""
    if schedule.publishing_open():
        return None
    return jsonify(error="Publishing is closed. You can add or change products "
                         "on Monday and Tuesday."), 403


@bp.post("/products")
def create_product():
    """FR-3 / P-1: add a product. It is visible to members straight away."""
    closed = _publishing_closed()
    if closed:
        return closed
    values, error = _read_product_form(json_body())
    if error:
        return jsonify(error=error), 400

    db = get_db()
    product_id = db.execute(
        """INSERT INTO products (producer_id, category_id, name, description,
                                 price_cents, unit, stock)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (g.user["id"], values["category_id"], values["name"], values["description"],
         values["price_cents"], values["unit"], values["stock"]),
    ).lastrowid
    db.commit()
    return jsonify(id=product_id, message=f"{values['name']} is now published."), 201


@bp.put("/products/<int:product_id>")
def update_product(product_id):
    """FR-4 / P-2: change the details, price and stock."""
    if _own_product(product_id) is None:
        return jsonify(error="Product not found."), 404
    closed = _publishing_closed()
    if closed:
        return closed
    values, error = _read_product_form(json_body())
    if error:
        return jsonify(error=error), 400

    db = get_db()
    db.execute(
        """UPDATE products
              SET name = ?, description = ?, category_id = ?, price_cents = ?,
                  unit = ?, stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND producer_id = ?""",
        (values["name"], values["description"], values["category_id"],
         values["price_cents"], values["unit"], values["stock"],
         product_id, g.user["id"]),
    )
    db.commit()
    return jsonify(message="Your changes have been saved.")


@bp.delete("/products/<int:product_id>")
def delete_product(product_id):
    """
    FR-4: remove a product. Allowed on any day, so a producer can always
    stop selling something they no longer have.
    The row is kept but hidden (is_active = 0): old orders still point to
    it. It is also taken out of every member's basket.
    """
    product = _own_product(product_id)
    if product is None:
        return jsonify(error="Product not found."), 404
    db = get_db()
    db.execute("UPDATE products SET is_active = 0 WHERE id = ? AND producer_id = ?",
               (product_id, g.user["id"]))
    db.execute("DELETE FROM basket_items WHERE product_id = ?", (product_id,))
    db.commit()
    return jsonify(message=f"{product['name']} has been removed.")


# ------------------------------------------------------------- orders

def _orders(statuses, month_only=False):
    """The producer's sub-orders in the given statuses, with their items."""
    db = get_db()
    placeholders = ", ".join("?" for _ in statuses)      # "?, ?" – still parameters
    sql = f"""SELECT so.id, so.status, so.ready_at, so.picked_up_at, so.delivered_at,
                     o.created_at, u.name AS member_name,
                     pp.name AS pickup_name, pp.address AS pickup_address
                FROM sub_orders so
                JOIN orders o ON o.id = so.order_id
                JOIN users u ON u.id = o.member_id
                JOIN pickup_points pp ON pp.id = o.pickup_point_id
               WHERE so.producer_id = ? AND so.status IN ({placeholders})"""
    params = [g.user["id"], *statuses]
    if month_only:
        sql += " AND strftime('%Y-%m', o.created_at) = strftime('%Y-%m', 'now', 'localtime')"
    sql += " ORDER BY o.created_at DESC, so.id DESC"

    result = []
    for row in db.execute(sql, params).fetchall():
        items = db.execute(
            "SELECT product_name, unit, quantity, price_cents FROM order_items"
            " WHERE sub_order_id = ? ORDER BY id", (row["id"],)).fetchall()
        order = dict(row)
        order["member"] = short_name(order.pop("member_name"))
        order["items"] = [dict(i) for i in items]
        order["total_cents"] = sum(i["price_cents"] * i["quantity"] for i in items)
        result.append(order)
    return result


@bp.get("/orders/pending")
def pending_orders():
    """FR-6 / PR-04: orders still at the farm, PENDING first, then READY."""
    orders = _orders(("PENDING", "READY"))
    orders.sort(key=lambda o: (o["status"] != "PENDING", o["created_at"]))
    return jsonify(orders=orders)


@bp.get("/orders/history")
def order_history():
    """
    FR-8 / PR-05: orders that have left the farm.
    ?filter=all        picked up + delivered (default)
    ?filter=delivered  delivered only
    ?filter=month      picked up + delivered, ordered this month
    """
    which = request.args.get("filter", "all")
    if which == "delivered":
        orders = _orders(("DELIVERED",))
    else:
        orders = _orders(("PICKED_UP", "DELIVERED"), month_only=(which == "month"))
    return jsonify(orders=orders)


@bp.post("/orders/<int:sub_order_id>/ready")
def mark_ready(sub_order_id):
    """FR-7 / P-3: PENDING -> READY, so the transporter can see it."""
    db = get_db()
    row = db.execute("SELECT status FROM sub_orders WHERE id = ? AND producer_id = ?",
                     (sub_order_id, g.user["id"])).fetchone()
    if row is None:
        return jsonify(error="Order not found."), 404
    if row["status"] != "PENDING":
        return jsonify(error="This order is already marked as ready."), 409

    db.execute("UPDATE sub_orders SET status = 'READY', ready_at = CURRENT_TIMESTAMP"
               " WHERE id = ? AND producer_id = ?", (sub_order_id, g.user["id"]))
    db.commit()
    return jsonify(id=sub_order_id, status="READY")
