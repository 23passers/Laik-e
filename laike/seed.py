"""
Demo data, so the app can be tested straight away.

The demo accounts are the personas from the A1 report.
All demo accounts use the same password:  Demo1234!

    admin@laik-e.test        Eric Karampetian   (administrator)
    producer@laik-e.test     Mpampis Tzokas     (producer)
    member@laik-e.test       Elena Papazekou    (member)
    transporter@laik-e.test  Stamatis Giozoglou (transporter)

The ".test" domain is reserved for testing, so these can never be real emails.
"""
from datetime import datetime, timedelta, timezone

from .auth import hash_password

DEMO_PASSWORD = "Demo1234!"


def _ago(days, hour=10):
    """
    A timestamp 'days' days ago, in SQLite's format and in UTC, the same
    time zone SQLite's CURRENT_TIMESTAMP uses. The browser converts UTC
    to the user's local time when it shows a date.
    """
    t = (datetime.now(timezone.utc) - timedelta(days=days)).replace(
        hour=hour, minute=0, second=0, microsecond=0)
    return t.strftime("%Y-%m-%d %H:%M:%S")


def seed(db):
    # Hash once and reuse: hashing is slow on purpose (it makes guessing
    # passwords slow for an attacker too).
    pw = hash_password(DEMO_PASSWORD)

    def add_user(name, email, role, status="active", phone=None):
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, phone, role, status)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, pw, phone, role, status),
        )
        return cur.lastrowid

    # ---- Users (one per persona + a few extra) ----------------------
    admin = add_user("Eric Karampetian", "admin@laik-e.test", "admin")
    mpampis = add_user("Mpampis Tzokas", "producer@laik-e.test", "producer", phone="6900 000 001")
    maria = add_user("Maria Lykou", "maria@laik-e.test", "producer")
    kostas = add_user("Kostas Dimou", "kostas@laik-e.test", "producer")
    fake = add_user("Fake Farm Ltd", "fake@laik-e.test", "producer", "blocked")
    elena = add_user("Elena Papazekou", "member@laik-e.test", "member", phone="6900 000 002")
    giorgos = add_user("Giorgos Kanellos", "giorgos@laik-e.test", "member")
    stamatis = add_user("Stamatis Giozoglou", "transporter@laik-e.test", "transporter",
                        phone="6900 000 003")

    # ---- Producer profiles (farm details + map position) -------------
    profiles = [
        (mpampis, "Tzokas Farm", "Vegetables from our fields and milk from our own cows.",
         "Marathonas", 38.1530, 23.9630),
        (maria, "Lykou Bees", "Thyme and pine honey, and jams made in small batches.",
         "Megara", 37.9960, 23.3440),
        (kostas, "Dimou Orchards", "Oranges, apples, free-range eggs and olive oil.",
         "Kalyvia", 37.8350, 23.9280),
        (fake, "Fake Farm Ltd", "Too good to be true.", "Unknown", 38.0400, 23.5400),
    ]
    db.executemany(
        "INSERT INTO producer_profiles"
        " (user_id, farm_name, description, location, latitude, longitude)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        profiles,
    )

    # ---- Categories ---------------------------------------------------
    cats = {}
    for name in ["Vegetables", "Fruit", "Dairy", "Honey", "Eggs", "Olive oil"]:
        cats[name] = db.execute(
            "INSERT INTO categories (name) VALUES (?)", (name,)).lastrowid

    # ---- Products (price in cents) ------------------------------------
    products = {}

    def add_product(producer, cat, name, price_cents, unit, stock, desc=None):
        products[name] = db.execute(
            "INSERT INTO products (producer_id, category_id, name, description,"
            " price_cents, unit, stock) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (producer, cats[cat], name, desc, price_cents, unit, stock),
        ).lastrowid

    add_product(mpampis, "Vegetables", "Tomatoes", 220, "kg", 40, "Sweet field tomatoes.")
    add_product(mpampis, "Vegetables", "Courgettes", 180, "kg", 25)
    add_product(mpampis, "Vegetables", "Cucumbers", 80, "piece", 60)
    add_product(mpampis, "Dairy", "Fresh milk", 150, "litre", 30, "From our own cows.")
    add_product(mpampis, "Dairy", "Feta cheese", 1100, "kg", 15)
    add_product(maria, "Honey", "Thyme honey", 900, "jar", 20, "450 g jar.")
    add_product(maria, "Honey", "Pine honey", 850, "jar", 18, "450 g jar.")
    add_product(maria, "Honey", "Fig jam", 550, "jar", 12)
    add_product(kostas, "Fruit", "Oranges", 120, "kg", 80)
    add_product(kostas, "Fruit", "Apples", 190, "kg", 50)
    add_product(kostas, "Eggs", "Free-range eggs", 420, "dozen", 20)
    add_product(kostas, "Olive oil", "Extra virgin olive oil", 1200, "litre", 25)
    add_product(fake, "Vegetables", "Miracle tomatoes", 10, "kg", 999)

    # ---- Pick-up points -------------------------------------------------
    central = db.execute(
        "INSERT INTO pickup_points (name, address, latitude, longitude)"
        " VALUES (?, ?, ?, ?)", ("Central", "12 Main St", 37.9838, 23.7275)).lastrowid
    north = db.execute(
        "INSERT INTO pickup_points (name, address, latitude, longitude)"
        " VALUES (?, ?, ?, ?)", ("North", "3 Park Ave", 38.0360, 23.8000)).lastrowid
    db.execute(
        "INSERT INTO pickup_points (name, address, latitude, longitude)"
        " VALUES (?, ?, ?, ?)", ("South", "45 Harbour Rd", 37.9310, 23.7080))

    # ---- Demo orders in every status -----------------------------------
    # Make sub-order numbers start at #1042, like the Figma design.
    db.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('sub_orders', 1041)")

    price = {row["name"]: row for row in db.execute(
        "SELECT name, price_cents, unit FROM products")}

    def add_order(member, pickup, days_ago, parts):
        """parts = [(producer, status, [(product name, qty), ...]), ...]"""
        order_id = db.execute(
            "INSERT INTO orders (member_id, pickup_point_id, created_at) VALUES (?, ?, ?)",
            (member, pickup, _ago(days_ago)),
        ).lastrowid
        for producer, status, items in parts:
            moved = status != "PENDING"
            sub_id = db.execute(
                "INSERT INTO sub_orders (order_id, producer_id, status, transporter_id,"
                " ready_at, picked_up_at, delivered_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    order_id, producer, status,
                    stamatis if status in ("PICKED_UP", "DELIVERED") else None,
                    _ago(days_ago - 1) if moved else None,
                    _ago(days_ago - 2) if status in ("PICKED_UP", "DELIVERED") else None,
                    _ago(days_ago - 2, 14) if status == "DELIVERED" else None,
                ),
            ).lastrowid
            for name, qty in items:
                p = price[name]
                db.execute(
                    "INSERT INTO order_items (sub_order_id, product_id, product_name,"
                    " unit, price_cents, quantity) VALUES (?, ?, ?, ?, ?, ?)",
                    (sub_id, products[name], name, p["unit"], p["price_cents"], qty),
                )

    # This week
    add_order(elena, central, 1, [
        (mpampis, "PENDING", [("Tomatoes", 2), ("Courgettes", 1)]),   # 1042
        (maria, "PENDING", [("Thyme honey", 1)]),                       # 1043
    ])
    add_order(giorgos, north, 2, [
        (mpampis, "READY", [("Tomatoes", 2), ("Courgettes", 1)]),     # 1044
        (kostas, "READY", [("Oranges", 3)]),                            # 1045
    ])
    add_order(elena, central, 3, [
        (kostas, "PICKED_UP", [("Apples", 2)]),                         # 1046
    ])
    # Last week (already delivered -> Elena may review these producers)
    add_order(elena, central, 9, [
        (mpampis, "DELIVERED", [("Feta cheese", 1)]),                  # 1047
        (maria, "DELIVERED", [("Pine honey", 1)]),                     # 1048
    ])

    # ---- Favourites and a review ---------------------------------------
    db.executemany(
        "INSERT INTO favourites (member_id, producer_id) VALUES (?, ?)",
        [(elena, mpampis), (elena, maria)],
    )
    db.execute(
        "INSERT INTO reviews (member_id, producer_id, rating, comment) VALUES (?, ?, ?, ?)",
        (elena, maria, 5, "The thyme honey is amazing, will order again!"),
    )

    db.commit()
