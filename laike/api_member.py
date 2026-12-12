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
        SELECT u.id, u.name, pp.farm_name, pp.location, pp.latitude, pp.longitude,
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
    return [dict(r, is_favourite=bool(r["is_favourite"])) for r in rows]


def _product_rows(extra_sql="", params=(), order="p.name COLLATE NOCASE", limit=None):
    """Active products of active producers, with producer and category names."""
    sql = f"""
        SELECT p.id, p.name, p.description, p.price_cents, p.unit, p.stock,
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
    return [dict(r) for r in get_db().execute(sql, params).fetchall()]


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
