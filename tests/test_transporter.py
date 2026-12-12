"""
Tests for the transporter (FR-17 to FR-20, stories T-1 to T-3),
the whole life of an order, and the database version check.
"""
import pytest

from laike.auth import hash_password
from laike.db import get_db
from laike.seed import DEMO_PASSWORD

MPAMPIS, KOSTAS = 2, 4


def login_as(client, email, password=DEMO_PASSWORD):
    client.post("/api/auth/login", json={"email": email, "password": password})


@pytest.fixture
def driver(client):
    login_as(client, "transporter@laik-e.test")          # Stamatis
    return client


def status(app, sub_order_id):
    with app.app_context():
        return get_db().execute("SELECT status FROM sub_orders WHERE id = ?",
                                (sub_order_id,)).fetchone()["status"]


def add_second_driver(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                   ("Nikos Driver", "driver2@laik-e.test", hash_password("secret123"), "transporter"))
        db.commit()


# ------------------------------------------------------------ access

@pytest.mark.parametrize("email", ["member@laik-e.test", "producer@laik-e.test", "admin@laik-e.test"])
def test_only_transporters_can_use_the_api(client, email):
    login_as(client, email)
    assert client.get("/api/transporter/ready").status_code == 403
    assert client.post("/api/transporter/orders/1044/pickup", json={}).status_code == 403


@pytest.mark.parametrize("url", ["/transporter", "/transporter/ready",
                                 "/transporter/transit", "/transporter/orders/1044"])
def test_transporter_pages(client, url):
    assert client.get(url).status_code == 302
    login_as(client, "member@laik-e.test")
    assert client.get(url).status_code == 403
    client.post("/api/auth/logout", json={})
    login_as(client, "transporter@laik-e.test")
    assert client.get(url).status_code == 200


# ------------------------------------------------------------ FR-17 / T-1

def test_ready_orders_grouped_by_farm_with_pickup_point(driver):
    farms = driver.get("/api/transporter/ready").get_json()["farms"]
    by_farm = {f["farm_name"]: [(o["id"], o["pickup_name"]) for o in f["orders"]] for f in farms}
    assert by_farm == {"Tzokas Farm": [(1044, "North")], "Dimou Orchards": [(1045, "North")]}


def test_pending_orders_are_not_shown(driver):
    """#1042 and #1043 are still PENDING at the farm."""
    ids = {o["id"] for f in driver.get("/api/transporter/ready").get_json()["farms"] for o in f["orders"]}
    assert 1042 not in ids and 1043 not in ids
    assert driver.get("/api/transporter/orders/1042").status_code == 404


def test_dashboard(driver):
    data = driver.get("/api/transporter/dashboard").get_json()
    assert data == {"driver": "Stamatis Giozoglou", "ready_orders": 2, "farms": 2,
                    "in_transit": 1, "pickup_points": 2}


def test_order_details(driver):
    order = driver.get("/api/transporter/orders/1044").get_json()
    assert order["farm_name"] == "Tzokas Farm" and order["pickup_name"] == "North"
    assert {i["product_name"] for i in order["items"]} == {"Tomatoes", "Courgettes"}


# ------------------------------------------------------------ FR-18 / T-2

def test_pick_up_one_order(driver, app):
    response = driver.post("/api/transporter/orders/1044/pickup", json={})
    assert response.get_json()["status"] == "PICKED_UP"
    assert status(app, 1044) == "PICKED_UP"


def test_pick_up_all_at_a_farm(driver, app):
    response = driver.post(f"/api/transporter/farms/{MPAMPIS}/pickup", json={})
    assert response.get_json()["picked_up"] == 1
    assert status(app, 1044) == "PICKED_UP"
    assert status(app, 1042) == "PENDING"            # not ready yet: left alone
    assert status(app, 1045) == "READY"              # another farm: left alone


def test_cannot_pick_up_a_pending_order(driver, app):
    assert driver.post("/api/transporter/orders/1042/pickup", json={}).status_code == 404
    assert driver.post(f"/api/transporter/farms/{MPAMPIS}/pickup", json={}).status_code == 200
    assert driver.post(f"/api/transporter/farms/{MPAMPIS}/pickup", json={}).status_code == 409


def test_two_drivers_cannot_both_pick_up_the_same_order(driver, app):
    add_second_driver(app)
    assert driver.post("/api/transporter/orders/1044/pickup", json={}).status_code == 200
    other = app.test_client()
    login_as(other, "driver2@laik-e.test", "secret123")
    assert other.post("/api/transporter/orders/1044/pickup", json={}).status_code == 404


# ------------------------------------------------------------ FR-19 / T-3

def test_deliver(driver, app):
    response = driver.post("/api/transporter/orders/1046/deliver", json={})
    assert response.get_json()["status"] == "DELIVERED"
    transit = driver.get("/api/transporter/transit").get_json()["points"]
    statuses = {o["id"]: o["status"] for p in transit for o in p["orders"]}
    assert statuses[1046] == "DELIVERED"             # stays on today's list


def test_cannot_deliver_before_pick_up(driver):
    assert driver.post("/api/transporter/orders/1044/deliver", json={}).status_code == 409


def test_only_the_driver_who_picked_it_up_can_deliver(app):
    add_second_driver(app)
    other = app.test_client()
    login_as(other, "driver2@laik-e.test", "secret123")
    assert other.post("/api/transporter/orders/1046/deliver", json={}).status_code == 404
    assert status(app, 1046) == "PICKED_UP"


def test_in_transit_is_grouped_by_pickup_point(driver):
    driver.post(f"/api/transporter/farms/{MPAMPIS}/pickup", json={})
    points = {p["name"]: [o["id"] for o in p["orders"]]
              for p in driver.get("/api/transporter/transit").get_json()["points"]}
    assert points == {"Central": [1046], "North": [1044]}


# ------------------------------------------------------------ FR-20: the whole life of an order

def test_full_order_lifecycle_and_everyone_sees_the_same_status(app, monkeypatch):
    from laike import schedule
    monkeypatch.setattr(schedule, "ordering_open", lambda now=None: True)

    member, producer, driver = app.test_client(), app.test_client(), app.test_client()
    login_as(member, "giorgos@laik-e.test")
    login_as(producer, "producer@laik-e.test")
    login_as(driver, "transporter@laik-e.test")

    with app.app_context():
        tomatoes = get_db().execute("SELECT id FROM products WHERE name = 'Tomatoes'").fetchone()["id"]
    member.post("/api/member/basket", json={"product_id": tomatoes, "quantity": 1})
    order = member.post("/api/member/orders", json={"pickup_point_id": 1}).get_json()
    sub_id = order["sub_orders"][0]["id"]

    def everyone_sees(expected):
        mine = {o["id"]: o["status"] for o in member.get("/api/member/orders").get_json()["orders"]}
        assert mine[sub_id] == expected
        farm = producer.get("/api/producer/orders/pending").get_json()["orders"] + \
            producer.get("/api/producer/orders/history").get_json()["orders"]
        assert {o["id"]: o["status"] for o in farm}[sub_id] == expected

    everyone_sees("PENDING")
    producer.post(f"/api/producer/orders/{sub_id}/ready", json={})
    everyone_sees("READY")
    driver.post(f"/api/transporter/orders/{sub_id}/pickup", json={})
    everyone_sees("PICKED_UP")
    driver.post(f"/api/transporter/orders/{sub_id}/deliver", json={})
    everyone_sees("DELIVERED")
    # ...and now Giorgos may review Mpampis (FR-16)
    assert member.get(f"/api/member/reviews/{MPAMPIS}").get_json()["allowed"] is True


# ------------------------------------------------------------ database version check

def test_old_database_gives_a_clear_message(app):
    with app.app_context():
        db = get_db()
        db.execute("PRAGMA user_version = 1")
        db.commit()
    client = app.test_client()
    page = client.get("/login")
    assert page.status_code == 503
    assert "flask --app laike seed-db" in page.get_data(as_text=True)
    api = client.get("/api/week")
    assert api.status_code == 503 and "seed-db" in api.get_json()["error"]


def test_missing_database_gives_the_same_message(tmp_path):
    from laike import create_app
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "none.sqlite")})
    assert app.test_client().get("/").status_code == 503
