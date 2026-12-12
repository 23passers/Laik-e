"""
Member API (stories M-1, M-2, M-3 / FR-9, FR-10, FR-11, FR-14).

What members can see:
- only ACTIVE producers (a blocked producer disappears from search,
  the map and the producer pages), and
- only ACTIVE products (a product removed by its producer is hidden).
Both rules live in the two SQL pieces below, so every route uses them.

The basket page and checkout come in the next step; here the member can
already ADD products to the basket and see the count in the top bar.
"""
from flask import Blueprint, g, jsonify, request

from . import schedule
from .auth import role_required
from .db import get_db
from .helpers import json_body
from .images import photo_url

bp = Blueprint("api_member", __name__, url_prefix="/api/member")

# Shared SQL conditions (fixed text, never built from user input)
VISIBLE_PRODUCER = "u.role = 'producer' AND u.status = 'active'"
VISIBLE_PRODUCT = "p.is_active = 1"

MAX_IN_BASKET = 100          # per product, to catch typing mistakes


@bp.before_request
@role_required("member")
def member_only():
    return None


def short_name(full_name):
    """'Elena Papazekou' -> 'Elena P.' (shown under reviews)."""
    parts = full_name.split()
    return full_name if len(parts) < 2 else f"{parts[0]} {parts[-1][0]}."


# ------------------------------------------------------------- helpers

def _producer_rows(extra_sql="", params=()):
    """
    Active producers with: farm details, the categories they sell,
    their average rating and number of reviews, and whether the
    logged-in member has them as a favourite.
    """
    sql = f"""
        SELECT u.id, u.name, pp.farm_name, pp.location, pp.latitude, pp.longitude, pp.photo,
               (SELECT GROUP_CONCAT(name, ', ') FROM (
                    SELECT DISTINCT c.name FROM products p
                      JOIN categories c ON c.id = p.category_id
                     WHERE p.producer_id = u.id AND {VISIBLE_PRODUCT}
                     ORDER BY c.id)) AS categories,
               (SELECT ROUND(AVG(rating), 1) FROM reviews r WHERE r.producer_id = u.id) AS rating,
               (SELECT COUNT(*) FROM reviews r WHERE r.producer_id = u.id) AS review_count,
               EXISTS (SELECT 1 FROM favourites f
                        WHERE f.producer_id = u.id AND f.member_id = ?) AS is_favourite
          FROM users u
          JOIN producer_profiles pp ON pp.user_id = u.id
         WHERE {VISIBLE_PRODUCER} {extra_sql}
         ORDER BY u.name COLLATE NOCASE"""
    rows = get_db().execute(sql, (g.user["id"], *params)).fetchall()
    return [_with_photo(dict(r, is_favourite=bool(r["is_favourite"]))) for r in rows]


def _with_photo(data):
    """Replaces the stored file name with the address the browser loads."""
    data["photo_url"] = photo_url(data.pop("photo", None))
    return data


def _product_rows(extra_sql="", params=(), order="p.name COLLATE NOCASE", limit=None):
    """Active products of active producers, with producer and category names."""
    sql = f"""
        SELECT p.id, p.name, p.description, p.price_cents, p.unit, p.stock, p.photo,
               c.id AS category_id, c.name AS category,
               u.id AS producer_id, u.name AS producer_name, pp.location
          FROM products p
          JOIN categories c ON c.id = p.category_id
          JOIN users u ON u.id = p.producer_id
          JOIN producer_profiles pp ON pp.user_id = u.id
         WHERE {VISIBLE_PRODUCT} AND {VISIBLE_PRODUCER} {extra_sql}
         ORDER BY {order}"""
    if limit:
        sql += f" LIMIT {int(limit)}"
    return [_with_photo(dict(r)) for r in get_db().execute(sql, params).fetchall()]


# ------------------------------------------------------------- home (M-01)

@bp.get("/home")
def home():
    """Member home: ordering window, producers, popular products."""
    # "Popular this week": the products ordered most in the last 7 days
    popular = _product_rows(
        extra_sql="""AND p.id IN (SELECT oi.product_id FROM order_items oi
                                    JOIN sub_orders so ON so.id = oi.sub_order_id
                                    JOIN orders o ON o.id = so.order_id
                                   WHERE o.created_at >= datetime('now', '-7 days'))""",
        order="""(SELECT SUM(oi.quantity) FROM order_items oi
                   WHERE oi.product_id = p.id) DESC, p.name""",
        limit=4,
    )
    if not popular:                  # nothing ordered yet: show the newest products
        popular = _product_rows(order="p.created_at DESC, p.id DESC", limit=4)

    return jsonify(
        ordering_open=schedule.ordering_open(),
        demo_mode=schedule.demo_mode(),
        producers=_producer_rows(),
        popular=popular,
    )


# ------------------------------------------------------------- search (FR-9)

@bp.get("/search")
def search():
    """
    FR-9: search producers AND products by name or category.

    /api/member/search?q=tomato             -> products and producers matching "tomato"
    /api/member/search?category=4           -> everything in category 4 (Honey)
    /api/member/search?q=honey&category=4   -> both conditions
    """
    q = request.args.get("q", "").strip()[:80]
    try:
        category = int(request.args.get("category", ""))
    except ValueError:
        category = None
    like = f"%{q}%"

    product_sql, product_params = "", []
    producer_sql, producer_params = "", []

    if q:
        # A product matches by its name, its category or its producer's name
        product_sql += " AND (p.name LIKE ? OR c.name LIKE ? OR u.name LIKE ? OR pp.farm_name LIKE ?)"
        product_params += [like, like, like, like]
        # A producer matches by name, farm, village, or a category they sell
        producer_sql += """ AND (u.name LIKE ? OR pp.farm_name LIKE ? OR pp.location LIKE ?
                             OR EXISTS (SELECT 1 FROM products p JOIN categories c ON c.id = p.category_id
                                         WHERE p.producer_id = u.id AND p.is_active = 1
                                           AND (c.name LIKE ? OR p.name LIKE ?)))"""
        producer_params += [like, like, like, like, like]
    if category:
        product_sql += " AND p.category_id = ?"
        product_params.append(category)
        producer_sql += """ AND EXISTS (SELECT 1 FROM products p WHERE p.producer_id = u.id
                                          AND p.is_active = 1 AND p.category_id = ?)"""
        producer_params.append(category)

    return jsonify(
        products=_product_rows(product_sql, product_params),
        producers=_producer_rows(producer_sql, producer_params),
    )


# ------------------------------------------------------------- producer page (M-03)

@bp.get("/producers/<int:producer_id>")
def producer_page(producer_id):
    found = _producer_rows("AND u.id = ?", (producer_id,))
    if not found:                     # unknown, blocked, or not a producer
        return jsonify(error="Producer not found."), 404
    producer = found[0]

    description = get_db().execute(
        "SELECT description FROM producer_profiles WHERE user_id = ?",
        (producer_id,)).fetchone()["description"]
    reviews = get_db().execute(
        """SELECT u.name, r.rating, r.comment, r.created_at
             FROM reviews r JOIN users u ON u.id = r.member_id
            WHERE r.producer_id = ? ORDER BY r.created_at DESC""",
        (producer_id,)).fetchall()

    producer["description"] = description
    producer["products"] = _product_rows("AND u.id = ?", (producer_id,))
    producer["reviews"] = [
        {"member": short_name(r["name"]), "rating": r["rating"],
         "comment": r["comment"], "created_at": r["created_at"]}
        for r in reviews
    ]
    return jsonify(producer)


# ------------------------------------------------------------- map (FR-10)

@bp.get("/map")
def producers_map():
    """FR-10: producers with a known location, for the map."""
    producers = [p for p in _producer_rows()
                 if p["latitude"] is not None and p["longitude"] is not None]
    return jsonify(producers=producers)


# ------------------------------------------------------------- favourites (FR-14)

def _visible_producer(producer_id):
    return get_db().execute(
        f"SELECT u.id FROM users u WHERE u.id = ? AND {VISIBLE_PRODUCER}",
        (producer_id,)).fetchone()


@bp.post("/favourites/<int:producer_id>")
def add_favourite(producer_id):
    if not _visible_producer(producer_id):
        return jsonify(error="Producer not found."), 404
    db = get_db()
    # INSERT OR IGNORE: pressing the heart twice does not create a duplicate
    db.execute("INSERT OR IGNORE INTO favourites (member_id, producer_id) VALUES (?, ?)",
               (g.user["id"], producer_id))
    db.commit()
    return jsonify(producer_id=producer_id, is_favourite=True)


@bp.delete("/favourites/<int:producer_id>")
def remove_favourite(producer_id):
    db = get_db()
    db.execute("DELETE FROM favourites WHERE member_id = ? AND producer_id = ?",
               (g.user["id"], producer_id))
    db.commit()
    return jsonify(producer_id=producer_id, is_favourite=False)


# ------------------------------------------------------------- basket (FR-11, first part)

def _basket_count():
    """How many items are in the basket (the number in the top bar)."""
    row = get_db().execute(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM basket_items WHERE member_id = ?",
        (g.user["id"],)).fetchone()
    return row["n"]


@bp.get("/basket/count")
def basket_count():
    return jsonify(count=_basket_count())


@bp.post("/basket")
def add_to_basket():
    """
    Add a product to the basket (or add more of it).
    Never more than the producer has in stock (P-2: "members can only
    order what I actually have").
    """
    data = json_body()
    try:
        product_id = int(data.get("product_id"))
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify(error="Please choose a product and a quantity."), 400
    if quantity < 1 or quantity > MAX_IN_BASKET:
        return jsonify(error="Please choose a quantity between 1 and 100."), 400

    found = _product_rows("AND p.id = ?", (product_id,))
    if not found:
        return jsonify(error="This product is no longer available."), 404
    product = found[0]

    db = get_db()
    row = db.execute("SELECT quantity FROM basket_items WHERE member_id = ? AND product_id = ?",
                     (g.user["id"], product_id)).fetchone()
    already = row["quantity"] if row else 0
    if already + quantity > product["stock"]:
        left = product["stock"] - already
        if left <= 0:
            return jsonify(error=f"Sorry, there is no more {product['name']} in stock."), 409
        return jsonify(error=f"Only {left} more of {product['name']} in stock."), 409

    # "Upsert": add a new row, or increase the quantity if it is already there
    db.execute(
        """INSERT INTO basket_items (member_id, product_id, quantity) VALUES (?, ?, ?)
           ON CONFLICT (member_id, product_id)
           DO UPDATE SET quantity = quantity + excluded.quantity""",
        (g.user["id"], product_id, quantity))
    db.commit()
    return jsonify(message=f"{product['name']} added to your basket.", count=_basket_count())


@bp.get("/basket")
def get_basket():
    """
    M-05: the basket, grouped by producer (one future sub-order each).
    Items whose product was removed, or whose producer was blocked,
    since they were added are taken out, and the member is told.
    """
    db = get_db()
    rows = db.execute(
        f"""SELECT b.product_id, b.quantity, p.name, p.unit, p.price_cents, p.stock,
                   c.name AS category, u.id AS producer_id, u.name AS producer_name,
                   ({VISIBLE_PRODUCT} AND {VISIBLE_PRODUCER}) AS available
              FROM basket_items b
              JOIN products p ON p.id = b.product_id
              JOIN categories c ON c.id = p.category_id
              JOIN users u ON u.id = p.producer_id
             WHERE b.member_id = ?
             ORDER BY u.name COLLATE NOCASE, p.name COLLATE NOCASE""",
        (g.user["id"],)).fetchall()

    removed = [r["name"] for r in rows if not r["available"]]
    if removed:
        db.execute(
            f"""DELETE FROM basket_items WHERE member_id = ? AND product_id IN (
                  SELECT p.id FROM products p JOIN users u ON u.id = p.producer_id
                   WHERE NOT ({VISIBLE_PRODUCT} AND {VISIBLE_PRODUCER}))""",
            (g.user["id"],))
        db.commit()

    groups = {}
    for r in rows:
        if not r["available"]:
            continue
        group = groups.setdefault(r["producer_id"], {
            "producer_id": r["producer_id"], "producer_name": r["producer_name"],
            "category": r["category"], "items": [], "subtotal_cents": 0})
        line = r["price_cents"] * r["quantity"]
        group["items"].append({
            "product_id": r["product_id"], "name": r["name"], "unit": r["unit"],
            "price_cents": r["price_cents"], "quantity": r["quantity"],
            "stock": r["stock"], "line_cents": line})
        group["subtotal_cents"] += line

    producers = list(groups.values())
    return jsonify(
        producers=producers,
        total_cents=sum(p["subtotal_cents"] for p in producers),
        count=sum(i["quantity"] for p in producers for i in p["items"]),
        removed=removed,
        ordering_open=schedule.ordering_open(),
    )


@bp.put("/basket/<int:product_id>")
def set_basket_quantity(product_id):
    """The − / + buttons: set the quantity (0 removes the product)."""
    try:
        quantity = int(json_body().get("quantity"))
    except (TypeError, ValueError):
        return jsonify(error="Please choose a quantity."), 400
    db = get_db()
    if quantity <= 0:
        db.execute("DELETE FROM basket_items WHERE member_id = ? AND product_id = ?",
                   (g.user["id"], product_id))
        db.commit()
        return jsonify(count=_basket_count())

    found = _product_rows("AND p.id = ?", (product_id,))
    if not found:
        return jsonify(error="This product is no longer available."), 404
    product = found[0]
    if quantity > min(product["stock"], MAX_IN_BASKET):
        return jsonify(error=f"Only {product['stock']} of {product['name']} in stock."), 409

    changed = db.execute("UPDATE basket_items SET quantity = ? WHERE member_id = ? AND product_id = ?",
                         (quantity, g.user["id"], product_id)).rowcount
    if not changed:
        return jsonify(error="This product is not in your basket."), 404
    db.commit()
    return jsonify(count=_basket_count())


# ------------------------------------------------------------- checkout (FR-11, 12, 13)

@bp.get("/pickup-points")
def pickup_points():
    rows = get_db().execute(
        "SELECT id, name, address, hours FROM pickup_points ORDER BY id").fetchall()
    return jsonify(pickup_points=[dict(r) for r in rows])


@bp.post("/orders")
def place_order():
    """
    M-06 Checkout. Story M-2's acceptance criterion: a basket with products
    from two or more producers is split into one sub-order per producer,
    all with the chosen pick-up point.

    Everything happens in ONE database transaction: either the whole order
    is saved (order, sub-orders, items, stock, empty basket) or, if any
    check fails half-way, nothing is saved at all ("rollback").
    """
    # FR-13: orders are accepted until Wednesday 23:59
    if not schedule.ordering_open():
        return jsonify(error="Ordering is closed for this week. "
                             "You can order again from Monday."), 403

    # FR-12: the member has to choose a pick-up point
    try:
        pickup_id = int(json_body().get("pickup_point_id"))
    except (TypeError, ValueError):
        return jsonify(error="Please choose a pick-up point."), 400
    db = get_db()
    pickup = db.execute("SELECT id, name, address, hours FROM pickup_points WHERE id = ?",
                        (pickup_id,)).fetchone()
    if pickup is None:
        return jsonify(error="Please choose a pick-up point."), 400

    items = db.execute(
        f"""SELECT b.product_id, b.quantity, p.name, p.unit, p.price_cents, p.producer_id,
                   u.name AS producer_name
              FROM basket_items b
              JOIN products p ON p.id = b.product_id
              JOIN users u ON u.id = p.producer_id
             WHERE b.member_id = ? AND {VISIBLE_PRODUCT} AND {VISIBLE_PRODUCER}
             ORDER BY u.name, p.name""",
        (g.user["id"],)).fetchall()
    if not items:
        return jsonify(error="Your basket is empty."), 400

    try:
        order_id = db.execute(
            "INSERT INTO orders (member_id, pickup_point_id) VALUES (?, ?)",
            (g.user["id"], pickup_id)).lastrowid

        sub_orders = {}                      # producer id -> summary
        for item in items:
            # Take the stock now. The WHERE makes this safe even if two
            # members order the last jar at the same moment: only one
            # UPDATE can succeed, the other changes 0 rows.
            taken = db.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                (item["quantity"], item["product_id"], item["quantity"])).rowcount
            if taken == 0:
                db.rollback()
                return jsonify(error=f"Sorry, there is not enough {item['name']} left. "
                                     "Please change the quantity in your basket."), 409

            sub = sub_orders.get(item["producer_id"])
            if sub is None:
                sub_id = db.execute(
                    "INSERT INTO sub_orders (order_id, producer_id) VALUES (?, ?)",
                    (order_id, item["producer_id"])).lastrowid
                sub = sub_orders[item["producer_id"]] = {
                    "id": sub_id, "producer_name": item["producer_name"],
                    "item_count": 0, "total_cents": 0, "status": "PENDING"}

            db.execute(
                """INSERT INTO order_items (sub_order_id, product_id, product_name, unit,
                                            price_cents, quantity)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (sub["id"], item["product_id"], item["name"], item["unit"],
                 item["price_cents"], item["quantity"]))
            sub["item_count"] += 1
            sub["total_cents"] += item["price_cents"] * item["quantity"]

        db.execute("DELETE FROM basket_items WHERE member_id = ?", (g.user["id"],))
        db.commit()
    except Exception:
        db.rollback()
        raise

    subs = list(sub_orders.values())
    return jsonify(order_id=order_id, pickup_point=dict(pickup), sub_orders=subs,
                   total_cents=sum(s["total_cents"] for s in subs)), 201


# ------------------------------------------------------------- my orders (FR-15)

def _my_sub_orders(extra_sql="", params=()):
    db = get_db()
    rows = db.execute(
        f"""SELECT so.id, so.order_id, so.status, so.delivered_at, o.created_at,
                   u.id AS producer_id, u.name AS producer_name,
                   pp.name AS pickup_name, pp.address AS pickup_address, pp.hours AS pickup_hours,
                   (SELECT c.name FROM order_items oi JOIN products p ON p.id = oi.product_id
                      JOIN categories c ON c.id = p.category_id
                     WHERE oi.sub_order_id = so.id LIMIT 1) AS category,
                   EXISTS (SELECT 1 FROM reviews r WHERE r.member_id = o.member_id
                                                     AND r.producer_id = so.producer_id) AS reviewed
              FROM sub_orders so
              JOIN orders o ON o.id = so.order_id
              JOIN users u ON u.id = so.producer_id
              JOIN pickup_points pp ON pp.id = o.pickup_point_id
             WHERE o.member_id = ? {extra_sql}
             ORDER BY o.created_at DESC, so.id DESC""",
        (g.user["id"], *params)).fetchall()
    result = []
    for r in rows:
        items = db.execute(
            "SELECT product_id, product_name, unit, quantity, price_cents FROM order_items"
            " WHERE sub_order_id = ? ORDER BY id", (r["id"],)).fetchall()
        order = dict(r, reviewed=bool(r["reviewed"]))
        order["items"] = [dict(i) for i in items]
        order["total_cents"] = sum(i["price_cents"] * i["quantity"] for i in items)
        result.append(order)
    return result


@bp.get("/orders")
def my_orders():
    """M-08: all my sub-orders, newest first, with their status (FR-20)."""
    return jsonify(orders=_my_sub_orders())


@bp.get("/orders/<int:order_id>")
def one_order(order_id):
    """M-07 Order placed: one checkout and its sub-orders."""
    subs = _my_sub_orders("AND o.id = ?", (order_id,))
    if not subs:
        return jsonify(error="Order not found."), 404
    first = subs[0]
    return jsonify(
        order_id=order_id,
        pickup_point={"name": first["pickup_name"], "address": first["pickup_address"],
                      "hours": first["pickup_hours"]},
        sub_orders=subs,
        total_cents=sum(s["total_cents"] for s in subs),
    )


@bp.post("/orders/<int:sub_order_id>/again")
def order_again(sub_order_id):
    """"Order again": put the same products back in the basket (what is still in stock)."""
    subs = _my_sub_orders("AND so.id = ?", (sub_order_id,))
    if not subs:
        return jsonify(error="Order not found."), 404

    db = get_db()
    added, missing = [], []
    for item in subs[0]["items"]:
        found = _product_rows("AND p.id = ?", (item["product_id"],)) if item["product_id"] else []
        if not found or found[0]["stock"] < 1:
            missing.append(item["product_name"])
            continue
        product = found[0]
        row = db.execute("SELECT quantity FROM basket_items WHERE member_id = ? AND product_id = ?",
                         (g.user["id"], product["id"])).fetchone()
        wanted = min(item["quantity"] + (row["quantity"] if row else 0), product["stock"])
        db.execute(
            """INSERT INTO basket_items (member_id, product_id, quantity) VALUES (?, ?, ?)
               ON CONFLICT (member_id, product_id) DO UPDATE SET quantity = excluded.quantity""",
            (g.user["id"], product["id"], wanted))
        added.append(product["name"])
    db.commit()

    if not added:
        return jsonify(error="None of these products are available this week."), 409
    message = f"Added to your basket: {', '.join(added)}."
    if missing:
        message += f" Not available: {', '.join(missing)}."
    return jsonify(message=message, count=_basket_count())


# ------------------------------------------------------------- reviews (FR-16)

def _delivered_from(producer_id):
    """The member's latest DELIVERED order from this producer, or None."""
    return get_db().execute(
        """SELECT so.delivered_at, o.created_at FROM sub_orders so
             JOIN orders o ON o.id = so.order_id
            WHERE o.member_id = ? AND so.producer_id = ? AND so.status = 'DELIVERED'
            ORDER BY o.created_at DESC LIMIT 1""",
        (g.user["id"], producer_id)).fetchone()


@bp.get("/reviews/<int:producer_id>")
def get_my_review(producer_id):
    """M-09: what the review page needs (and whether a review is allowed)."""
    producer = _producer_rows("AND u.id = ?", (producer_id,))
    if not producer:
        return jsonify(error="Producer not found."), 404
    delivered = _delivered_from(producer_id)
    mine = get_db().execute("SELECT rating, comment FROM reviews WHERE member_id = ? AND producer_id = ?",
                            (g.user["id"], producer_id)).fetchone()
    return jsonify(
        producer_id=producer_id,
        producer_name=producer[0]["name"],
        allowed=delivered is not None,
        last_order=dict(delivered) if delivered else None,
        review=dict(mine) if mine else None,
    )


@bp.put("/reviews/<int:producer_id>")
def save_review(producer_id):
    """
    FR-16: a member can only review a producer they have received an order
    from. One review per producer: writing again replaces the old one.
    """
    if not _producer_rows("AND u.id = ?", (producer_id,)):
        return jsonify(error="Producer not found."), 404
    if _delivered_from(producer_id) is None:
        return jsonify(error="You can review a producer after you have received an order from them."), 403

    data = json_body()
    try:
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    if rating < 1 or rating > 5:
        return jsonify(error="Please choose from 1 to 5 stars."), 400
    comment = (data.get("comment") or "").strip()[:500] if isinstance(data.get("comment"), str) else ""

    db = get_db()
    db.execute(
        """INSERT INTO reviews (member_id, producer_id, rating, comment) VALUES (?, ?, ?, ?)
           ON CONFLICT (member_id, producer_id)
           DO UPDATE SET rating = excluded.rating, comment = excluded.comment,
                         created_at = CURRENT_TIMESTAMP""",
        (g.user["id"], producer_id, rating, comment or None))
    db.commit()
    return jsonify(message="Thank you! Your review has been saved.")


# ------------------------------------------------------------- favourites page (FR-14)

@bp.get("/favourites")
def favourites():
    """M-10: my favourite producers."""
    return jsonify(producers=_producer_rows(
        "AND EXISTS (SELECT 1 FROM favourites f WHERE f.producer_id = u.id AND f.member_id = ?)",
        (g.user["id"],)))
