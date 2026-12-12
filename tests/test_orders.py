"""
Tests for the basket, checkout, orders, reviews and favourites
(FR-11 to FR-16, story M-2 and M-3).
"""
from datetime import datetime

import pytest

from laike import schedule
from laike.db import get_db
from laike.seed import DEMO_PASSWORD

MPAMPIS, MARIA, KOSTAS = 2, 3, 4
TUESDAY = datetime(2026, 12, 8, 10, 0)
THURSDAY = datetime(2026, 12, 10, 10, 0)


def login_as(client, email):
    client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})


@pytest.fixture
def member(client):
    login_as(client, "member@laik-e.test")             # Elena
    return client


@pytest.fixture
def ordering_open(monkeypatch):
    monkeypatch.setattr(schedule, "_now", lambda now=None: TUESDAY)


@pytest.fixture
def ordering_closed(monkeypatch):
    monkeypatch.setattr(schedule, "_now", lambda now=None: THURSDAY)


def pid(app, name):
    with app.app_context():
        return get_db().execute("SELECT id FROM products WHERE name = ?", (name,)).fetchone()["id"]


def stock(app, name):
    with app.app_context():
        return get_db().execute("SELECT stock FROM products WHERE name = ?", (name,)).fetchone()["stock"]


def fill_basket(client, app):
    """Two producers: Mpampis (tomatoes, courgettes) and Maria (honey)."""
    client.post("/api/member/basket", json={"product_id": pid(app, "Tomatoes"), "quantity": 2})
    client.post("/api/member/basket", json={"product_id": pid(app, "Courgettes"), "quantity": 1})
    client.post("/api/member/basket", json={"product_id": pid(app, "Thyme honey"), "quantity": 1})


# ------------------------------------------------------------ pages

@pytest.mark.parametrize("url", ["/basket", "/checkout", "/orders", "/favourites",
                                 "/orders/1/placed", "/producers/2/review"])
def test_step6_pages_are_for_members(client, url):
    assert client.get(url).status_code == 302
    login_as(client, "admin@laik-e.test")
    assert client.get(url).status_code == 403
    client.post("/api/auth/logout", json={})
    login_as(client, "member@laik-e.test")
    assert client.get(url).status_code == 200


# ------------------------------------------------------------ basket (FR-11)

def test_basket_is_grouped_by_producer(member, app):
    fill_basket(member, app)
    data = member.get("/api/member/basket").get_json()
    groups = {g["producer_name"]: g for g in data["producers"]}
    assert set(groups) == {"Mpampis Tzokas", "Maria Lykou"}
    assert groups["Mpampis Tzokas"]["subtotal_cents"] == 2 * 220 + 180
    assert data["total_cents"] == 2 * 220 + 180 + 900
    assert data["count"] == 4


def test_change_and_remove_quantity(member, app):
    fill_basket(member, app)
    tomatoes = pid(app, "Tomatoes")
    assert member.put(f"/api/member/basket/{tomatoes}", json={"quantity": 5}).get_json()["count"] == 7
    assert member.put(f"/api/member/basket/{tomatoes}", json={"quantity": 0}).get_json()["count"] == 2


def test_cannot_set_more_than_stock(member, app):
    fill_basket(member, app)
    jam = pid(app, "Thyme honey")                       # 20 in stock
    assert member.put(f"/api/member/basket/{jam}", json={"quantity": 21}).status_code == 409


def test_blocked_producer_products_leave_the_basket(member, app):
    fill_basket(member, app)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE users SET status = 'blocked' WHERE id = ?", (MARIA,))
        db.commit()
    data = member.get("/api/member/basket").get_json()
    assert data["removed"] == ["Thyme honey"]
    assert [g["producer_name"] for g in data["producers"]] == ["Mpampis Tzokas"]


# ------------------------------------------------------------ checkout (FR-11, 12, 13)

def test_checkout_splits_into_one_sub_order_per_producer(member, app, ordering_open):
    """Story M-2 acceptance criterion."""
    fill_basket(member, app)
    response = member.post("/api/member/orders", json={"pickup_point_id": 1})
    assert response.status_code == 201
    data = response.get_json()
    assert {s["producer_name"] for s in data["sub_orders"]} == {"Mpampis Tzokas", "Maria Lykou"}
    assert all(s["status"] == "PENDING" for s in data["sub_orders"])
    assert data["total_cents"] == 1520

    with app.app_context():
        db = get_db()
        subs = db.execute("SELECT so.producer_id, o.pickup_point_id FROM sub_orders so"
                          " JOIN orders o ON o.id = so.order_id WHERE o.id = ?",
                          (data["order_id"],)).fetchall()
    assert len(subs) == 2
    assert {s["pickup_point_id"] for s in subs} == {1}        # all with the chosen point


def test_checkout_takes_the_stock_and_empties_the_basket(member, app, ordering_open):
    before = stock(app, "Tomatoes")
    fill_basket(member, app)
    member.post("/api/member/orders", json={"pickup_point_id": 2})
    assert stock(app, "Tomatoes") == before - 2
    assert member.get("/api/member/basket/count").get_json()["count"] == 0


def test_new_order_reaches_the_producer(member, app, ordering_open):
    """P-3: the producer sees the new order in Pending orders."""
    fill_basket(member, app)
    order = member.post("/api/member/orders", json={"pickup_point_id": 1}).get_json()
    member.post("/api/auth/logout", json={})
    login_as(member, "maria@laik-e.test")
    pending = member.get("/api/producer/orders/pending").get_json()["orders"]
    new_ids = {s["id"] for s in order["sub_orders"]}
    assert any(o["id"] in new_ids and o["items"][0]["product_name"] == "Thyme honey" for o in pending)


def test_cannot_order_after_wednesday(member, app, ordering_closed):
    """FR-13"""
    fill_basket(member, app)
    response = member.post("/api/member/orders", json={"pickup_point_id": 1})
    assert response.status_code == 403
    assert member.get("/api/member/basket/count").get_json()["count"] == 4   # basket kept


@pytest.mark.parametrize("pickup", [None, 999, "abc"])
def test_pickup_point_is_required(member, app, ordering_open, pickup):
    """FR-12"""
    fill_basket(member, app)
    assert member.post("/api/member/orders", json={"pickup_point_id": pickup}).status_code == 400


def test_empty_basket_cannot_be_ordered(member, ordering_open):
    assert member.post("/api/member/orders", json={"pickup_point_id": 1}).status_code == 400


def test_stock_change_cancels_the_whole_order(member, app, ordering_open):
    """If one product ran out meanwhile, NOTHING is saved (transaction rollback)."""
    fill_basket(member, app)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE products SET stock = 0 WHERE name = 'Thyme honey'")
        db.commit()
        orders_before = db.execute("SELECT COUNT(*) AS n FROM orders").fetchone()["n"]
    tomatoes_before = stock(app, "Tomatoes")

    response = member.post("/api/member/orders", json={"pickup_point_id": 1})
    assert response.status_code == 409
    assert "Thyme honey" in response.get_json()["error"]
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) AS n FROM orders").fetchone()["n"] == orders_before
    assert stock(app, "Tomatoes") == tomatoes_before          # not taken either
    assert member.get("/api/member/basket/count").get_json()["count"] == 4


# ------------------------------------------------------------ my orders (FR-15, FR-20)

def test_my_orders_are_only_mine(member):
    ids = {o["id"] for o in member.get("/api/member/orders").get_json()["orders"]}
    assert ids == {1042, 1043, 1046, 1047, 1048}          # not Giorgos' #1044/#1045


def test_my_orders_show_the_same_status_as_the_producer(member, app):
    """NFR-5 / FR-20: one status for everyone."""
    member.post("/api/auth/logout", json={})
    login_as(member, "producer@laik-e.test")
    member.post("/api/producer/orders/1042/ready", json={})
    member.post("/api/auth/logout", json={})
    login_as(member, "member@laik-e.test")
    orders = {o["id"]: o for o in member.get("/api/member/orders").get_json()["orders"]}
    assert orders[1042]["status"] == "READY"


def test_cannot_open_someone_elses_order(member):
    assert member.get("/api/member/orders/2").status_code == 404           # Giorgos' order


def test_order_again(member, app):
    response = member.post("/api/member/orders/1047/again", json={})       # Feta cheese 1 kg
    assert response.status_code == 200
    assert "Feta cheese" in response.get_json()["message"]
    assert member.get("/api/member/basket/count").get_json()["count"] == 1


# ------------------------------------------------------------ reviews (FR-16)

def test_review_after_delivery(member):
    assert member.get(f"/api/member/reviews/{MPAMPIS}").get_json()["allowed"] is True
    response = member.put(f"/api/member/reviews/{MPAMPIS}", json={"rating": 4, "comment": "Great feta"})
    assert response.status_code == 200
    page = member.get(f"/api/member/producers/{MPAMPIS}").get_json()
    assert page["rating"] == 4.0 and page["review_count"] == 1


def test_writing_again_replaces_the_review(member):
    member.put(f"/api/member/reviews/{MARIA}", json={"rating": 3, "comment": "OK"})
    page = member.get(f"/api/member/producers/{MARIA}").get_json()
    assert page["review_count"] == 1 and page["rating"] == 3.0


def test_no_review_without_a_delivered_order(member):
    """Kostas' order #1046 is only picked up, not delivered."""
    assert member.get(f"/api/member/reviews/{KOSTAS}").get_json()["allowed"] is False
    assert member.put(f"/api/member/reviews/{KOSTAS}", json={"rating": 5}).status_code == 403


@pytest.mark.parametrize("rating", [0, 6, "five", None])
def test_rating_must_be_1_to_5(member, rating):
    assert member.put(f"/api/member/reviews/{MPAMPIS}", json={"rating": rating}).status_code == 400


# ------------------------------------------------------------ favourites (FR-14)

def test_favourites_page(member):
    names = {p["name"] for p in member.get("/api/member/favourites").get_json()["producers"]}
    assert names == {"Mpampis Tzokas", "Maria Lykou"}
    member.delete(f"/api/member/favourites/{MARIA}", json={})
    names = {p["name"] for p in member.get("/api/member/favourites").get_json()["producers"]}
    assert names == {"Mpampis Tzokas"}
