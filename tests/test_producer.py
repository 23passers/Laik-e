"""Tests for the producer features (FR-3 to FR-8, stories P-1 to P-3)."""
from datetime import datetime

import pytest

from laike import schedule
from laike.db import get_db
from laike.seed import DEMO_PASSWORD

TUESDAY = datetime(2026, 12, 8, 10, 0)
FRIDAY = datetime(2026, 12, 11, 10, 0)


def login_as(client, email):
    client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})


@pytest.fixture
def producer(client):
    """Logged in as Mpampis (Tzokas Farm)."""
    login_as(client, "producer@laik-e.test")
    return client


@pytest.fixture
def publishing_open(monkeypatch):
    """Pretend it is Tuesday, so publishing is open (FR-5)."""
    monkeypatch.setattr(schedule, "_now", lambda now=None: TUESDAY)


@pytest.fixture
def publishing_closed(monkeypatch):
    """Pretend it is Friday, so publishing is closed (FR-5)."""
    monkeypatch.setattr(schedule, "_now", lambda now=None: FRIDAY)


def product_id(app, name):
    with app.app_context():
        return get_db().execute("SELECT id FROM products WHERE name = ?",
                                (name,)).fetchone()["id"]


NEW_PRODUCT = {"name": "Spinach", "category_id": 1, "price": "1,50",
               "unit": "bunch", "stock": "20", "description": "Fresh from the field"}


# ------------------------------------------------------------ access

@pytest.mark.parametrize("email", ["member@laik-e.test", "transporter@laik-e.test",
                                   "admin@laik-e.test"])
def test_only_producers_can_use_the_producer_api(client, email):
    login_as(client, email)
    assert client.get("/api/producer/products").status_code == 403
    assert client.post("/api/producer/products", json=NEW_PRODUCT).status_code == 403


@pytest.mark.parametrize("url", ["/producer", "/producer/products", "/producer/products/new",
                                 "/producer/products/1/edit", "/producer/orders",
                                 "/producer/history"])
def test_producer_pages(client, url):
    assert client.get(url).status_code == 302              # visitor -> login
    login_as(client, "member@laik-e.test")
    assert client.get(url).status_code == 403              # wrong role
    client.post("/api/auth/logout", json={})
    login_as(client, "producer@laik-e.test")
    assert client.get(url).status_code == 200


# ------------------------------------------------------------ dashboard

def test_dashboard(producer):
    data = producer.get("/api/producer/dashboard").get_json()
    assert data["first_name"] == "Mpampis"
    assert data["pending_orders"] == 1                 # #1042
    assert data["products_listed"] == 5
    week = {p["name"]: p["quantity"] for p in data["this_week"]}
    assert week == {"Tomatoes": 4, "Courgettes": 2}    # #1042 + #1044 (ready)


# ------------------------------------------------------------ products

def test_list_shows_only_own_products(producer):
    names = {p["name"] for p in producer.get("/api/producer/products").get_json()["products"]}
    assert names == {"Tomatoes", "Courgettes", "Cucumbers", "Fresh milk", "Feta cheese"}


def test_add_product_on_tuesday(producer, publishing_open, app):
    """FR-3 / P-1: one form; the price accepts a comma."""
    response = producer.post("/api/producer/products", json=NEW_PRODUCT)
    assert response.status_code == 201
    with app.app_context():
        row = get_db().execute("SELECT * FROM products WHERE name = 'Spinach'").fetchone()
    assert row["price_cents"] == 150
    assert row["stock"] == 20 and row["unit"] == "bunch" and row["is_active"] == 1


def test_cannot_add_product_on_friday(producer, publishing_closed):
    """FR-5: publishing only Monday–Tuesday."""
    response = producer.post("/api/producer/products", json=NEW_PRODUCT)
    assert response.status_code == 403
    assert "Monday and Tuesday" in response.get_json()["error"]


def test_demo_mode_allows_publishing_any_day(app, publishing_closed):
    app.config["DEMO_MODE"] = True
    client = app.test_client()
    login_as(client, "producer@laik-e.test")
    assert client.post("/api/producer/products", json=NEW_PRODUCT).status_code == 201


@pytest.mark.parametrize("field,value", [
    ("name", "A"), ("category_id", 999), ("category_id", "abc"),
    ("price", "free"), ("price", "0"), ("price", "-3"), ("price", "99999"),
    ("unit", "ton"), ("stock", "-1"), ("stock", "2.5"),
])
def test_invalid_product_is_refused(producer, publishing_open, field, value):
    data = dict(NEW_PRODUCT, **{field: value})
    assert producer.post("/api/producer/products", json=data).status_code == 400


def test_edit_price_and_stock(producer, publishing_open, app):
    """FR-4 / P-2"""
    pid = product_id(app, "Tomatoes")
    data = {"name": "Tomatoes", "category_id": 1, "price": "2.50", "unit": "kg", "stock": 35}
    assert producer.put(f"/api/producer/products/{pid}", json=data).status_code == 200
    product = producer.get(f"/api/producer/products/{pid}").get_json()
    assert product["price_cents"] == 250 and product["stock"] == 35


def test_cannot_edit_on_friday(producer, publishing_closed, app):
    pid = product_id(app, "Tomatoes")
    data = {"name": "Tomatoes", "category_id": 1, "price": "9", "unit": "kg", "stock": 1}
    assert producer.put(f"/api/producer/products/{pid}", json=data).status_code == 403


def test_cannot_see_or_edit_another_producers_product(producer, publishing_open, app):
    honey = product_id(app, "Thyme honey")          # belongs to Maria
    assert producer.get(f"/api/producer/products/{honey}").status_code == 404
    data = {"name": "Mine now", "category_id": 4, "price": "1", "unit": "jar", "stock": 1}
    assert producer.put(f"/api/producer/products/{honey}", json=data).status_code == 404
    assert producer.delete(f"/api/producer/products/{honey}", json={}).status_code == 404


def test_delete_product_any_day(producer, publishing_closed, app):
    """FR-4: removing is allowed even outside Mon–Tue; it leaves baskets too."""
    pid = product_id(app, "Cucumbers")
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO basket_items (member_id, product_id, quantity) VALUES (6, ?, 2)",
                   (pid,))
        db.commit()

    assert producer.delete(f"/api/producer/products/{pid}", json={}).status_code == 200
    names = {p["name"] for p in producer.get("/api/producer/products").get_json()["products"]}
    assert "Cucumbers" not in names
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT is_active FROM products WHERE id = ?",
                          (pid,)).fetchone()["is_active"] == 0
        assert db.execute("SELECT COUNT(*) AS n FROM basket_items WHERE product_id = ?",
                          (pid,)).fetchone()["n"] == 0


# ------------------------------------------------------------ orders

def test_pending_orders_are_own_and_pending_first(producer):
    """FR-6"""
    orders = producer.get("/api/producer/orders/pending").get_json()["orders"]
    assert [(o["id"], o["status"]) for o in orders] == [(1042, "PENDING"), (1044, "READY")]
    first = orders[0]
    assert first["member"] == "Elena P."                  # no full surname
    assert first["pickup_name"] == "Central"
    assert {i["product_name"] for i in first["items"]} == {"Tomatoes", "Courgettes"}


def test_mark_as_ready(producer, app):
    """FR-7 / P-3: PENDING -> READY."""
    response = producer.post("/api/producer/orders/1042/ready", json={})
    assert response.get_json()["status"] == "READY"
    with app.app_context():
        row = get_db().execute("SELECT status, ready_at FROM sub_orders WHERE id = 1042").fetchone()
    assert row["status"] == "READY" and row["ready_at"] is not None


def test_cannot_mark_ready_twice(producer):
    assert producer.post("/api/producer/orders/1044/ready", json={}).status_code == 409


def test_cannot_mark_another_producers_order(producer):
    assert producer.post("/api/producer/orders/1043/ready", json={}).status_code == 404  # Maria's


def test_history_shows_orders_that_left_the_farm(producer):
    """FR-8: delivered orders appear in the history."""
    orders = producer.get("/api/producer/orders/history").get_json()["orders"]
    assert [(o["id"], o["status"]) for o in orders] == [(1047, "DELIVERED")]
    assert orders[0]["total_cents"] == 1100


def test_history_filter_delivered(app):
    client = app.test_client()
    login_as(client, "kostas@laik-e.test")             # #1046 is PICKED_UP
    all_ids = [o["id"] for o in client.get("/api/producer/orders/history").get_json()["orders"]]
    delivered = client.get("/api/producer/orders/history?filter=delivered").get_json()["orders"]
    assert all_ids == [1046]
    assert delivered == []
